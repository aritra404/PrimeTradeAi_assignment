import argparse
import io
import json
import logging
import sys
import time

import numpy as np
import pandas as pd
import yaml


def get_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",    required=True)
    parser.add_argument("--config",   required=True)
    parser.add_argument("--output",   required=True)
    parser.add_argument("--log-file", required=True)
    return parser.parse_args()


def setup_logger(log_path):
    logger = logging.getLogger("pipeline")
    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S"
    )

    fh = logging.FileHandler(log_path, mode="w")
    fh.setFormatter(formatter)

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger


def load_config(path):
    with open(path, "r") as f:
        cfg = yaml.safe_load(f)

    for key in ("seed", "window", "version"):
        if key not in cfg:
            raise ValueError(f"Missing key in config: '{key}'")

    if not isinstance(cfg["seed"], int):
        raise ValueError("'seed' must be an integer")

    if not isinstance(cfg["window"], int) or cfg["window"] < 1:
        raise ValueError("'window' must be a positive integer")

    return cfg


def load_data(path, logger):
    # the dataset has each row wrapped in quotes so we have clean that
    with open(path, "r") as f:
        raw = f.read()

    lines = raw.splitlines()
    cleaned = []
    for line in lines:
        line = line.strip()
        if line.startswith('"') and line.endswith('"'):
            line = line[1:-1]
        cleaned.append(line)

    content = "\n".join(cleaned)
    df = pd.read_csv(io.StringIO(content))

    if df.empty:
        raise ValueError("Input file is empty")

    if "close" not in df.columns:
        raise ValueError(f"'close' column not found. Columns: {list(df.columns)}")

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    bad = df["close"].isna().sum()
    if bad:
        logger.warning(f"Dropping {bad} rows with invalid close values")
        df = df.dropna(subset=["close"]).reset_index(drop=True)

    if df.empty:
        raise ValueError("No valid rows left after cleaning")

    logger.info(f"Loaded {len(df)} rows from {path}")
    return df


def run_pipeline(df, window, logger):
    logger.info(f"Computing {window}-period rolling mean")
    df["rolling_mean"] = df["close"].rolling(window=window).mean()

    logger.info("Generating signal: 1 if close > rolling_mean else 0")
    mask = df["rolling_mean"].notna()
    df.loc[mask, "signal"] = (
        df.loc[mask, "close"] > df.loc[mask, "rolling_mean"]
    ).astype(int)

    return df


def write_output(path, payload):
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)


def main():
    args = get_args()
    logger = setup_logger(args.log_file)

    logger.info("Job started")
    start = time.time()
    version = "unknown"

    try:
        cfg = load_config(args.config)
        version = cfg["version"]
        logger.info(f"Config loaded: seed={cfg['seed']}, window={cfg['window']}, version={version}")

        np.random.seed(cfg["seed"])

        df = load_data(args.input, logger)

        df = run_pipeline(df, cfg["window"], logger)

        valid = df["signal"].dropna()
        rows_processed = len(valid)
        signal_rate = round(float(valid.mean()), 4)
        latency_ms = round((time.time() - start) * 1000)

        result = {
            "version":        version,
            "rows_processed": rows_processed,
            "metric":         "signal_rate",
            "value":          signal_rate,
            "latency_ms":     latency_ms,
            "seed":           cfg["seed"],
            "status":         "success",
        }

        write_output(args.output, result)

        logger.info(f"rows_processed={rows_processed} | signal_rate={signal_rate} | latency_ms={latency_ms}")
        logger.info("Job finished successfully")

        print(json.dumps(result, indent=2))
        sys.exit(0)

    except Exception as e:
        latency_ms = round((time.time() - start) * 1000)
        logger.error(f"Job failed: {str(e)}", exc_info=True)

        error_result = {
            "version":       version,
            "status":        "error",
            "error_message": str(e),
            "latency_ms":    latency_ms,
        }
        try:
            write_output(args.output, error_result)
        except Exception:
            pass

        print(json.dumps(error_result, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()