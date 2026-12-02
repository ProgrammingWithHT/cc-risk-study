"""Paths, thresholds and constants shared by the pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "projects.yaml"
DATA = ROOT / "data"
INTERIM = DATA / "interim"          # cloned repositories and function sources (not committed)
RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"

SEED = 42

# McCabe/SEI risk bands used as the classification target.
LOW_MAX = 10      # CC <= 10       -> Low
MEDIUM_MAX = 20   # 11 <= CC <= 20 -> Medium; CC > 20 -> High
RISK_ORDER = ["Low", "Medium", "High"]

# Features available to the metric-based classifiers. CC itself, the Halstead counts (which
# include decision keywords) and the Maintainability Index (which contains CC) are excluded
# to avoid target leakage.
FEATURES = ["nloc", "token_count", "length", "parameter_count", "is_php"]
SIZE_FEATURES = ["nloc", "token_count", "length"]

EXTENSIONS = {".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".php": "PHP"}

# Directory names never analysed (tests, docs, bundled third-party code, build output).
EXCLUDED_DIRS = {
    "node_modules", "vendor", "bower_components", "third_party", "third-party", "thirdparty", "external",
    "dist", "build", "coverage", "tmp", "temp", "test", "tests", "__tests__", "spec", "specs",
    "fixtures", "fixture", "examples", "example", "docs", "doc", "benchmark", "benchmarks",
    "stubs", "polyfills", "js/dist",
}
