"""Optional stand-alone pipeline runner:  python main.py"""
from config import OUTPUT_DIR, TOPIC
from analysis.pipeline import PipelineError, run_pipeline

if __name__ == "__main__":
    try:
        res = run_pipeline(TOPIC, OUTPUT_DIR)
        print("Done. Rows analysed:", res["meta"]["n_final"], "| runtime:", res["meta"]["runtime_s"], "s")
    except PipelineError as e:
        print("Pipeline error:", e)
