# -*- coding: utf-8 -*-
"""
공감챗봇용 감정 분류 모델 학습 v3 (케어퐁)
- v2 대비 개선 4가지:
  (1) 시드 완전 고정 → 재현성 확보 (같은 코드 = 같은 결과)
  (2) --model 옵션 → 여러 사전학습 모델 바꿔끼워 비교 (klue/bert, KcELECTRA 등)
  (3) class weight 옵션 → 약한 클래스(불안/슬픔) 보강
  (4) 추론 함수 predict() 저장 → "문장 넣으면 감정" (서빙하는 쪽에 넘길 핵심)

- 데이터: AI허브 '공감형 대화'(71305) JSON  → info.speaker_emotion(6종), info.id(세션)
- 산출: AUC(macro OvR), F1, accuracy, confusion matrix + results/CSV 누적

실행:
  # 기본(klue/bert) 시드 고정 전체
  python train_empathy_v3.py --data_root "." --label_mode emotion6
  # 다른 모델로 비교
  python train_empathy_v3.py --data_root "." --label_mode emotion6 --model "beomi/KcELECTRA-base-v2022"
  python train_empathy_v3.py --data_root "." --label_mode emotion6 --model "monologg/koelectra-base-v3-discriminator"
  # 약한 클래스 보강
  python train_empathy_v3.py --data_root "." --label_mode emotion6 --class_weight
  # 빠른 점검
  python train_empathy_v3.py --data_root "." --label_mode emotion6 --sample 20000 --epochs 1
"""

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"  # OMP 중복 에러 회피 (import보다 먼저)

import argparse
import glob
import json
import random
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.metrics import (
    accuracy_score, f1_score, roc_auc_score,
    classification_report, confusion_matrix,
)
from sklearn.preprocessing import label_binarize
from sklearn.utils.class_weight import compute_class_weight
from transformers import (
    AutoTokenizer, AutoModelForSequenceClassification,
    TrainingArguments, Trainer, DataCollatorWithPadding,
)
from datasets import Dataset

DEFAULT_MODEL = "klue/bert-base"
EMOTION6 = ["분노", "기쁨", "불안", "슬픔", "당황", "상처"]
STRESS3_MAP = {
    "분노": "고부하", "불안": "고부하", "상처": "고부하",
    "슬픔": "중간",   "당황": "중간",
    "기쁨": "평온",
}
STRESS3 = ["고부하", "중간", "평온"]


# ====================================================================
# (1) 시드 완전 고정 — 재현성
# ====================================================================
def set_seed(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    # 완전 결정론적 실행 (약간 느려질 수 있으나 재현성 보장)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    os.environ["PYTHONHASHSEED"] = str(seed)


def to_label_name(emo6, label_mode):
    return emo6 if label_mode == "emotion6" else STRESS3_MAP[emo6]


# 감성대화말뭉치 감정코드(E01~E60) → 6대분류. 10개씩 끊기는 AI허브 공식 체계.
def ecode_to_6(etype):
    """E18 → '슬픔' 식 변환. E01~10 분노 / 11~20 슬픔 / 21~30 불안 / 31~40 상처 / 41~50 당황 / 51~60 기쁨."""
    try:
        n = int(str(etype).upper().lstrip("E"))
    except Exception:
        return None
    if   1  <= n <= 10: return "분노"
    elif 11 <= n <= 20: return "슬픔"
    elif 21 <= n <= 30: return "불안"
    elif 31 <= n <= 40: return "상처"
    elif 41 <= n <= 50: return "당황"
    elif 51 <= n <= 60: return "기쁨"
    return None


def build_empathy(data_root, label_mode, speaker_only=True):
    """공감형 대화 JSON → (text, label_name, group). group = 세션 id(info.id).
    ※ info+utterances 구조인 파일만 사용 (다른 JSON은 건너뜀)."""
    rows = []
    files = glob.glob(os.path.join(data_root, "**", "*.json"), recursive=True)
    print(f"[공감형] JSON 후보 {len(files)}개")
    skipped = 0
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            skipped += 1
            continue
        # 공감형 구조가 아니면 skip (감성대화 통합 json·config 등 걸러냄)
        if not isinstance(d, dict) or "utterances" not in d or "info" not in d:
            skipped += 1
            continue
        info = d.get("info", {})
        emo = info.get("speaker_emotion")
        sid = info.get("id")
        if emo not in EMOTION6 or not sid:
            skipped += 1
            continue
        label_name = to_label_name(emo, label_mode)
        for utt in d.get("utterances", []):
            if speaker_only and utt.get("role") != "speaker":
                continue
            text = (utt.get("text") or "").strip()
            if len(text) < 2:
                continue
            rows.append({"text": text, "label_name": label_name, "group": f"emp_{sid}"})
    df = pd.DataFrame(rows)
    print(f"[공감형] 발화 {len(df)}건, 세션 {df['group'].nunique() if len(df) else 0}개 (스킵 {skipped})")
    return df


def build_corpus(corpus_path, label_mode):
    """감성대화말뭉치 통합 JSON → (text, label_name, group).
    구조: [{profile:{emotion:{type:'E18'}}, talk:{content:{HS01,HS02,HS03,...}, id:{talk-id}}}, ...]
    HS* = 사람(감정화자) 발화만 사용. 라벨은 E코드→6종."""
    if not corpus_path or not os.path.exists(corpus_path):
        print(f"[감성말뭉치] 경로 없음 — 건너뜀: {corpus_path}")
        return pd.DataFrame(columns=["text", "label_name", "group"])
    with open(corpus_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    rows = []
    skipped = 0
    for item in data:
        etype = item.get("profile", {}).get("emotion", {}).get("type")
        emo6 = ecode_to_6(etype)
        if emo6 is None:
            skipped += 1
            continue
        label_name = to_label_name(emo6, label_mode)
        talk = item.get("talk", {})
        tid = talk.get("id", {}).get("talk-id", f"corp_{len(rows)}")
        content = talk.get("content", {})
        for k, text in content.items():
            if not k.startswith("HS"):   # HS = 사람 발화만 (SS=공감답변 제외)
                continue
            text = (text or "").strip()
            if len(text) < 2:
                continue
            rows.append({"text": text, "label_name": label_name, "group": f"corp_{tid}"})
    df = pd.DataFrame(rows)
    print(f"[감성말뭉치] 발화 {len(df)}건, 세션 {df['group'].nunique() if len(df) else 0}개 (스킵 {skipped})")
    return df


def make_compute_metrics(num_labels):
    def compute_metrics(eval_pred):
        logits, labels = eval_pred
        probs = torch.softmax(torch.tensor(logits), dim=-1).numpy()
        preds = probs.argmax(axis=-1)
        acc = accuracy_score(labels, preds)
        f1 = f1_score(labels, preds, average="macro")
        try:
            y_bin = label_binarize(labels, classes=list(range(num_labels)))
            auc = roc_auc_score(y_bin, probs, average="macro", multi_class="ovr")
        except Exception as e:
            auc = float("nan"); print("[AUC skip]", e)
        return {"accuracy": acc, "f1_macro": f1, "auc_macro_ovr": auc}
    return compute_metrics


def group_split(df, test_size, seed=42):
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    idx_tr, idx_te = next(gss.split(df, groups=df["group"]))
    return df.iloc[idx_tr].reset_index(drop=True), df.iloc[idx_te].reset_index(drop=True)


# ====================================================================
# (3) class weight 적용을 위한 커스텀 Trainer
# ====================================================================
class WeightedTrainer(Trainer):
    def __init__(self, class_weights=None, **kwargs):
        super().__init__(**kwargs)
        self.class_weights = class_weights

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        logits = outputs.logits
        if self.class_weights is not None:
            w = self.class_weights.to(logits.device)
            loss_fct = nn.CrossEntropyLoss(weight=w)
        else:
            loss_fct = nn.CrossEntropyLoss()
        loss = loss_fct(logits.view(-1, logits.size(-1)), labels.view(-1))
        return (loss, outputs) if return_outputs else loss


def run_cv(df, args, names, num_labels, name2id):
    """세션 단위 GroupKFold 교차검증. fold별 성능 + 평균±표준편차를 CSV로 저장.
    - 단일 홀드아웃보다 일반화 추정이 탄탄함 (전 데이터가 돌아가며 1번씩 test).
    - 하이퍼파라미터는 고정(바깥 CV만) → nested CV의 간소화 버전.
    - 모델은 저장하지 않음(지표 추정 전용). 실제 서빙 모델은 --cv 없이 따로 학습."""
    import datetime, shutil
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    def tok(b): return tokenizer(b["text"], truncation=True, max_length=args.max_len)
    model_tag = args.model.split("/")[-1]
    gkf = GroupKFold(n_splits=args.cv)
    rows = []
    print(f"\n===== {args.cv}-fold GroupKFold 교차검증 시작 (세션 단위, 누수 차단) =====")
    for fold, (idx_tr, idx_te) in enumerate(gkf.split(df, groups=df["group"]), 1):
        set_seed(args.seed)  # fold마다 동일 초기화 → 재현성
        tr = df.iloc[idx_tr].reset_index(drop=True)
        te = df.iloc[idx_te].reset_index(drop=True)
        overlap = set(tr["group"]) & set(te["group"])
        print(f"\n--- Fold {fold}/{args.cv} --- train {len(tr)} / test {len(te)} "
              f"(세션겹침 {len(overlap)}, 0이어야 정상)")
        ds_tr = Dataset.from_pandas(tr[["text", "label"]], preserve_index=False).map(tok, batched=True)
        ds_te = Dataset.from_pandas(te[["text", "label"]], preserve_index=False).map(tok, batched=True)

        class_weights = None
        if args.class_weight:
            cw = compute_class_weight("balanced", classes=np.arange(num_labels), y=tr["label"].values)
            class_weights = torch.tensor(cw, dtype=torch.float)

        model = AutoModelForSequenceClassification.from_pretrained(
            args.model, num_labels=num_labels,
            id2label={i: n for i, n in enumerate(names)}, label2id=name2id)
        tmp_dir = f"./_cv_tmp_fold{fold}"
        targs = TrainingArguments(
            output_dir=tmp_dir, num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
            learning_rate=args.lr, eval_strategy="no", save_strategy="no",
            logging_steps=200, report_to="none", seed=args.seed, data_seed=args.seed)
        tk = dict(model=model, args=targs, train_dataset=ds_tr,
                  data_collator=DataCollatorWithPadding(tokenizer),
                  compute_metrics=make_compute_metrics(num_labels))
        try:
            trainer = WeightedTrainer(class_weights=class_weights, processing_class=tokenizer, **tk)
        except TypeError:
            trainer = WeightedTrainer(class_weights=class_weights, tokenizer=tokenizer, **tk)

        trainer.train()
        pred = trainer.predict(ds_te)
        y_true, y_pred = pred.label_ids, pred.predictions.argmax(axis=-1)
        probs = torch.softmax(torch.tensor(pred.predictions), dim=-1).numpy()
        acc = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, average="macro")
        try:
            y_bin = label_binarize(y_true, classes=list(range(num_labels)))
            auc = roc_auc_score(y_bin, probs, average="macro", multi_class="ovr")
        except Exception as e:
            auc = float("nan"); print("[AUC skip]", e)
        print(f"  ▶ Fold {fold}: acc={acc:.4f}  f1={f1:.4f}  auc={auc:.4f}")
        rows.append({"fold": fold, "n_test": len(te), "accuracy": round(acc, 4),
                     "f1_macro": round(f1, 4), "auc_macro_ovr": round(auc, 4)})
        shutil.rmtree(tmp_dir, ignore_errors=True)  # 폴드 체크포인트 정리 (디스크 절약)

    cv_df = pd.DataFrame(rows)
    cols = ["accuracy", "f1_macro", "auc_macro_ovr"]
    mean = cv_df[cols].mean().round(4)
    std = cv_df[cols].std().round(4)
    print("\n===== 교차검증 결과 =====")
    print(cv_df.to_string(index=False))
    print(f"\n[평균]     acc={mean['accuracy']}  f1={mean['f1_macro']}  auc={mean['auc_macro_ovr']}")
    print(f"[표준편차]  acc={std['accuracy']}  f1={std['f1_macro']}  auc={std['auc_macro_ovr']}")
    print(f"\n→ 문서에 적을 값: AUC {mean['auc_macro_ovr']} ± {std['auc_macro_ovr']} "
          f"({args.cv}-fold 세션 CV)")

    res_dir = "results"; os.makedirs(res_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%m%d_%H%M")
    cv_df.loc[len(cv_df)] = {"fold": "mean", "n_test": "", **mean.to_dict()}
    cv_df.loc[len(cv_df)] = {"fold": "std", "n_test": "", **std.to_dict()}
    cv_path = os.path.join(res_dir, f"cv{args.cv}_{args.label_mode}_{model_tag}_s{args.seed}_{stamp}.csv")
    cv_df.to_csv(cv_path, index=False, encoding="utf-8-sig")
    print(f"[CSV] 교차검증 결과 저장 → {cv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_root", required=True)
    ap.add_argument("--label_mode", default="emotion6", choices=["emotion6", "stress3"])
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="사전학습 모델 (klue/bert-base, beomi/KcELECTRA-base-v2022, monologg/koelectra-base-v3-discriminator 등)")
    ap.add_argument("--class_weight", action="store_true",
                    help="약한 클래스 보강 (불균형 보정)")
    ap.add_argument("--aihub_corpus", default="",
                    help="감성대화말뭉치 통합 JSON 경로 (주면 공감형과 합쳐서 학습)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--max_len", type=int, default=64)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--cv", type=int, default=0,
                    help="N을 주면 세션 단위 GroupKFold N겹 교차검증 실행 (예: --cv 5). "
                         "단일 홀드아웃 대신 fold별 AUC + 평균±표준편차를 CSV로 저장. 모델 저장은 안 함.")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    set_seed(args.seed)  # ★ 제일 먼저 시드 고정
    print(f"[CUDA] {torch.cuda.is_available()} / [시드] {args.seed} 고정")
    names = EMOTION6 if args.label_mode == "emotion6" else STRESS3
    num_labels = len(names)
    name2id = {n: i for i, n in enumerate(names)}
    model_tag = args.model.split("/")[-1]  # 결과 파일명용 짧은 이름
    _mt = "_merged" if args.aihub_corpus else ""
    out_dir = args.out or f"./model_{args.label_mode}_{model_tag}{_mt}_s{args.seed}"
    print(f"[모델] {args.model} / [라벨모드] {args.label_mode} → {names}")

    df = build_empathy(args.data_root, args.label_mode)
    merged_tag = ""
    if args.aihub_corpus:
        corpus_df = build_corpus(args.aihub_corpus, args.label_mode)
        df = pd.concat([df, corpus_df], ignore_index=True)
        merged_tag = "_merged"
        print(f"[합계] 공감형+감성말뭉치 = 발화 {len(df)}건")
    if len(df) == 0:
        raise SystemExit("데이터 없음.")
    df["label"] = df["label_name"].map(name2id)

    if args.sample and args.sample < len(df):
        df = df.sample(n=args.sample, random_state=args.seed).reset_index(drop=True)
        print(f"[샘플링] {len(df)}건")

    print("[라벨 분포]\n", df["label_name"].value_counts())

    # ── 교차검증 모드: --cv N 주면 여기서 N겹 CV 돌리고 종료 ──
    if args.cv and args.cv >= 2:
        run_cv(df, args, names, num_labels, name2id)
        return

    train_df, temp_df = group_split(df, test_size=0.2, seed=args.seed)
    val_df, test_df = group_split(temp_df, test_size=0.5, seed=args.seed)
    overlap = set(train_df["group"]) & set(test_df["group"])
    print(f"[누수점검] train∩test 세션 겹침: {len(overlap)}개 (0이어야 정상)")
    print(f"[분할] train {len(train_df)} / val {len(val_df)} / test {len(test_df)}")

    # class weight 계산
    class_weights = None
    if args.class_weight:
        cw = compute_class_weight("balanced", classes=np.arange(num_labels),
                                  y=train_df["label"].values)
        class_weights = torch.tensor(cw, dtype=torch.float)
        print(f"[class weight] {dict(zip(names, cw.round(3)))}")

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    def tok(b): return tokenizer(b["text"], truncation=True, max_length=args.max_len)
    ds_tr = Dataset.from_pandas(train_df[["text", "label"]], preserve_index=False).map(tok, batched=True)
    ds_va = Dataset.from_pandas(val_df[["text", "label"]], preserve_index=False).map(tok, batched=True)
    ds_te = Dataset.from_pandas(test_df[["text", "label"]], preserve_index=False).map(tok, batched=True)

    model = AutoModelForSequenceClassification.from_pretrained(
        args.model, num_labels=num_labels,
        id2label={i: n for i, n in enumerate(names)}, label2id=name2id,
    )
    targs = TrainingArguments(
        output_dir=out_dir, num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch, per_device_eval_batch_size=args.batch,
        learning_rate=args.lr, eval_strategy="epoch", save_strategy="epoch",
        load_best_model_at_end=True, metric_for_best_model="f1_macro",
        logging_steps=100, report_to="none", seed=args.seed, data_seed=args.seed,
    )
    tk = dict(model=model, args=targs, train_dataset=ds_tr, eval_dataset=ds_va,
              data_collator=DataCollatorWithPadding(tokenizer),
              compute_metrics=make_compute_metrics(num_labels))
    try:
        trainer = WeightedTrainer(class_weights=class_weights, processing_class=tokenizer, **tk)
    except TypeError:
        trainer = WeightedTrainer(class_weights=class_weights, tokenizer=tokenizer, **tk)

    print("\n===== 학습 시작 =====")
    trainer.train()
    print("\n===== 테스트셋 평가 (세션분할 = 진짜 성능) =====")
    eval_metrics = trainer.evaluate(ds_te)
    print(eval_metrics)

    pred = trainer.predict(ds_te)
    y_true, y_pred = pred.label_ids, pred.predictions.argmax(axis=-1)
    probs = torch.softmax(torch.tensor(pred.predictions), dim=-1).numpy()
    print("\n[classification_report]")
    print(classification_report(y_true, y_pred, target_names=names, digits=3))
    print("[confusion_matrix] 행=정답, 열=예측\n", confusion_matrix(y_true, y_pred))

    trainer.save_model(out_dir); tokenizer.save_pretrained(out_dir)
    print(f"\n[저장완료] {out_dir}")

    # ================= (4) 추론 함수 저장 — 서빙하는 쪽에 넘길 핵심 =================
    predict_code = f'''# -*- coding: utf-8 -*-
"""
감정 분류 추론 함수 — 학습된 모델을 불러와 "문장 → 감정" 반환.
CPU에서도 가볍게 동작. 백엔드/서빙 쪽에서 이 함수를 import 해서 쓰면 됨.

사용 예:
    from predict import EmotionClassifier
    clf = EmotionClassifier("{out_dir}")
    print(clf.predict("회의가 또 잡혔어 진짜 지친다"))
    # → {{'emotion': '슬픔', 'confidence': 0.82, 'all_probs': {{...}}}}
"""
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

class EmotionClassifier:
    def __init__(self, model_dir="{out_dir}", device=None):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(self.device).eval()
        self.id2label = self.model.config.id2label

    @torch.no_grad()
    def predict(self, text, max_len={args.max_len}):
        enc = self.tokenizer(text, truncation=True, max_length=max_len, return_tensors="pt").to(self.device)
        logits = self.model(**enc).logits
        probs = torch.softmax(logits, dim=-1)[0].cpu().numpy()
        idx = int(probs.argmax())
        return {{
            "emotion": self.id2label[idx],
            "confidence": round(float(probs[idx]), 4),
            "all_probs": {{self.id2label[i]: round(float(p), 4) for i, p in enumerate(probs)}},
        }}

if __name__ == "__main__":
    clf = EmotionClassifier()
    for s in ["회의가 또 잡혔어 진짜 지친다", "오늘 칭찬받아서 너무 기뻐", "자꾸 실수할까봐 불안해"]:
        print(s, "→", clf.predict(s))
'''
    with open(os.path.join(out_dir, "predict.py"), "w", encoding="utf-8") as f:
        f.write(predict_code)
    print(f"[추론함수] {out_dir}/predict.py 저장 (서빙 쪽에 이 폴더째 넘기면 됨)")

    # ================= CSV 결과 저장 =================
    import datetime
    res_dir = "results"
    os.makedirs(res_dir, exist_ok=True)
    run_name = f"{args.label_mode}_{model_tag}{merged_tag}{'_cw' if args.class_weight else ''}" \
               f"_s{args.seed}{'_sample' if args.sample else ''}"
    stamp = datetime.datetime.now().strftime("%m%d_%H%M")

    summary_path = os.path.join(res_dir, "experiments_summary.csv")
    summary_row = {
        "run": run_name, "time": stamp, "model": args.model, "label_mode": args.label_mode,
        "class_weight": args.class_weight, "seed": args.seed, "epochs": args.epochs,
        "n_test": len(test_df),
        "accuracy": round(eval_metrics.get("eval_accuracy", float("nan")), 4),
        "f1_macro": round(eval_metrics.get("eval_f1_macro", float("nan")), 4),
        "auc_macro_ovr": round(eval_metrics.get("eval_auc_macro_ovr", float("nan")), 4),
    }
    pd.DataFrame([summary_row]).to_csv(
        summary_path, mode="a", header=not os.path.exists(summary_path),
        index=False, encoding="utf-8-sig")
    print(f"[CSV] 지표 누적 → {summary_path}")

    rep = classification_report(y_true, y_pred, target_names=names, output_dict=True, digits=4)
    pd.DataFrame(rep).transpose().to_csv(
        os.path.join(res_dir, f"report_{run_name}_{stamp}.csv"), encoding="utf-8-sig")

    pred_df = test_df.copy()
    pred_df["true"] = [names[i] for i in y_true]
    pred_df["pred"] = [names[i] for i in y_pred]
    pred_df["correct"] = pred_df["true"] == pred_df["pred"]
    pred_df["confidence"] = probs.max(axis=1).round(4)
    pred_df[["text", "true", "pred", "correct", "confidence"]].to_csv(
        os.path.join(res_dir, f"predictions_{run_name}_{stamp}.csv"),
        index=False, encoding="utf-8-sig")

    cm = confusion_matrix(y_true, y_pred)
    pd.DataFrame(cm, index=[f"정답_{n}" for n in names],
                 columns=[f"예측_{n}" for n in names]).to_csv(
        os.path.join(res_dir, f"confusion_{run_name}_{stamp}.csv"), encoding="utf-8-sig")
    print(f"[CSV] 4종 저장 완료 (run={run_name}). experiments_summary.csv로 모델별 비교.")


if __name__ == "__main__":
    main()
