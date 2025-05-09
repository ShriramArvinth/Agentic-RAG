import pandas as pd
import numpy as np
import os
from dotenv import load_dotenv
from ragas import evaluate, SingleTurnSample, EvaluationDataset
from ragas.metrics import (
    ContextPrecision,
    ContextRecall,
    ContextEntityRecall,
    NoiseSensitivity,
    AnswerRelevancy as ResponseRelevancy,
    Faithfulness,
    RubricsScore
)
from ragas.run_config import RunConfig
from ragas.llms import LlamaIndexLLMWrapper
from ragas.embeddings import LlamaIndexEmbeddingsWrapper

from llama_index.llms.anthropic import Anthropic
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

# === Load Environment ===
load_dotenv()
API_KEY = os.getenv("ANTHROPIC_API_KEY")
if not API_KEY:
    raise ValueError("ANTHROPIC_API_KEY is not set. Please check your .env file.")

# === Step 1: Initialize LLM and Embeddings ===
def initialize_llm_and_embeddings():
    llm = Anthropic(
        model="claude-3-sonnet-20240229",
        api_key=API_KEY,
        temperature=0.0,
        max_tokens=4096
    )
    evaluator_llm = LlamaIndexLLMWrapper(llm)

    embedding_model = HuggingFaceEmbedding(model_name="neuml/pubmedbert-base-embeddings")
    wrapped_embeddings = LlamaIndexEmbeddingsWrapper(embedding_model)

    return evaluator_llm, wrapped_embeddings

# === Step 2: Load CSV and Clean ===
def load_and_clean_data(csv_file_path):
    df = pd.read_csv(csv_file_path, encoding="utf-8", quotechar='"', delimiter=',')

    required_columns = ['query', 'ground_truth', 'ai_response']
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    context_cols = [col for col in df.columns if col.startswith('retrieved_context')]
    if not context_cols:
        raise ValueError("No 'retrieved_context_' columns found.")

    df_clean = df.dropna(subset=required_columns)
    return df_clean, context_cols

# === Step 3: Prepare Samples ===
def prepare_samples(df, context_cols):
    samples = []
    valid_indexes = []

    for idx, row in df.iterrows():
        try:
            contexts = [str(row[col]) for col in context_cols if pd.notna(row[col])]
            if not contexts:
                continue

            sample = SingleTurnSample(
                user_input=str(row['query']),
                retrieved_contexts=contexts,
                response=str(row['ai_response']),
                reference=str(row['ground_truth'])
            )
            samples.append(sample)
            valid_indexes.append(idx)
        except Exception as e:
            print(f"Row {idx} skipped: {e}")
            continue

    return samples, valid_indexes

# === Step 4: Evaluate Metrics ===
def evaluate_metrics(dataset, evaluator_llm, wrapped_embeddings):
    results = {}

    # === ACTIVE: RubricsScore ===
    rubrics = {
        "score1_description": "The response is entirely incorrect and fails to address any aspect of the reference.",
        "score2_description": "The response contains partial accuracy but includes major errors or significant omissions that affect its relevance to the reference.",
        "score3_description": "The response is mostly accurate but lacks clarity, thoroughness, or minor details needed to fully address the reference.",
        "score4_description": "The response is accurate and clear, with only minor omissions or slight inaccuracies in addressing the reference.",
        "score5_description": "The response is completely accurate, clear, and thoroughly addresses the reference without any errors or omissions.",
    }

    print("Evaluating RubricsScore...")
    scorer = RubricsScore(rubrics=rubrics, llm=evaluator_llm)
    rubric_scores = []

    for sample in dataset:
        try:
            score = scorer.single_turn_score(sample)
            rubric_scores.append(score)
        except Exception as e:
            print(f"⚠️ RubricsScore failed on sample: {e}")
            rubric_scores.append(np.nan)

    results["rubrics_score"] = rubric_scores

    standard_metrics = [
        ContextPrecision(),
        ContextRecall(),
        ContextEntityRecall(),
        ResponseRelevancy(embeddings=wrapped_embeddings),
        Faithfulness()
    ]
    
    for metric in standard_metrics:
        try:
            print(f"Evaluating {metric.name}...")
            result = evaluate(
                dataset=dataset,
                llm=evaluator_llm,
                embeddings=wrapped_embeddings,
                metrics=[metric],
                run_config=RunConfig(max_workers=1, timeout=600)
            )
            results[metric.name] = result[metric.name]
        except Exception as e:
            print(f"⚠️ {metric.name} failed: {e}")
            results[metric.name] = [np.nan] * len(dataset)

    try:
        print("Evaluating noise_sensitivity...")
        ns_metric = NoiseSensitivity(llm=evaluator_llm)
        ns_result = evaluate(
            dataset=dataset,
            llm=evaluator_llm,
            embeddings=wrapped_embeddings,
            metrics=[ns_metric],
            run_config=RunConfig(max_workers=1, timeout=600)
        )
        key = next(iter(ns_result.keys()))
        results["noise_sensitivity"] = ns_result[key]
    except Exception as e:
        print(f"⚠️ noise_sensitivity failed: {e}")
        results["noise_sensitivity"] = [np.nan] * len(dataset)

    return results

# === Step 5: Run End-to-End Evaluation ===
def run_evaluation(csv_file_path):
    evaluator_llm, wrapped_embeddings = initialize_llm_and_embeddings()
    df_clean, context_cols = load_and_clean_data(csv_file_path)

    samples, valid_indexes = prepare_samples(df_clean, context_cols)
    if not samples:
        raise ValueError("No valid samples after preparation.")

    dataset = EvaluationDataset(samples)
    results = evaluate_metrics(dataset, evaluator_llm, wrapped_embeddings)

    results_df = pd.DataFrame(results, index=range(len(samples)))
    for col in results_df.columns:
        df_clean.loc[valid_indexes, col] = results_df[col].values

    print(f"✅ Processed {len(samples)} / {len(df_clean)} samples")

    output_path = csv_file_path.replace(".csv", "_evaluated.csv")
    df_clean.to_csv(output_path, index=False)
    print(f"Results saved to: {output_path}")
    return df_clean

# === Entry Point ===
if __name__ == "__main__":
    import traceback
    try:
        path = "/home/icliniq/evaluation-project/newscvsample.csv"  # Update path if needed
        print("🔍 Running evaluation...")
        df_result = run_evaluation(path)
        print(df_result.head())
    except Exception as e:
        print("❌ Evaluation failed:", e)
        traceback.print_exc()
