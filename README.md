# Primetrade AI

This is my submission for the ML/MLOps Engineering Internship Task 0.

The script reads a CSV file with OHLCV stock data, computes a rolling mean on the close price, generates a buy/sell signal, and saves the results to a JSON file. It also logs everything that happens during the run.

---

## How to run locally

Make sure you have Python 3.9+ installed.

First install the required packages:

```bash
pip install -r requirements.txt
```

Then run the script:

```bash
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

After it runs you'll see two new files — `metrics.json` with the results and `run.log` with the full logs.

---

## How to run with Docker

Make sure Docker Desktop is installed and running.

Build the image:

```bash
docker build -t mlops-task .
```

Run it:

```bash
docker run --rm mlops-task
```

The data and config files are already inside the container so no extra setup is needed. The final output gets printed to the terminal.

---

## Example output (metrics.json)

```json
{
  "version": "v1",
  "rows_processed": 9996,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 60,
  "seed": 42,
  "status": "success"
}
```

Note: rows_processed is 9996 and not 10000 because the first 4 rows don't have enough previous data to compute a 5-period rolling mean, so they are skipped.

---

## Config options

The config.yaml file has three fields:

- `seed` — makes the run deterministic (same output every time)
- `window` — how many periods to use for the rolling mean
- `version` — just a label that shows up in the output

---

## If something goes wrong

The script will still write a metrics.json even if it fails, so you can always check what happened:

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Description of what went wrong",
  "latency_ms": 5
}
```

Detailed logs are always saved to run.log as well.