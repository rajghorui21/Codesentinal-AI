"""Binary classification benchmark on synthetic examples only."""

import argparse, asyncio, json, time, os
from dotenv import load_dotenv
from backend.app.quality import quality_review
from backend.app.ai import suggest

CASES = [
    ("def add(x, values=[]):\n    values.append(x)\n    return values", True),
    ("def f(*, cache={}):\n    cache[1]=2\n    return cache", True),
    ("def avg(x):\n    return sum(x)/len(x)", True),
    ("def bad(:", True),
    ("def first(x):\n    return x[0] if not x else None", True),
    ("def ok(x):\n    return x+1", False),
    ("def avg(x):\n    if not x: raise ValueError()\n    return sum(x)/len(x)", False),
    ("def copy(x):\n    return list(x)", False),
    ("def count(xs):\n    return len(xs)", False),
    ("def lookup(items):\n    return items[0]", True),
    (
        "def safe(items):\n    if len(items)==0: return 0\n    return sum(items)/len(items)",
        False,
    ),
    ("def reset(cache=None):\n    return {} if cache is None else cache", False),
    ("def bad_name():\n    return undefined_name", True),
    ("def unused():\n    import math\n    return 2", True),
    ("def copy_tuple(xs=()):\n    return list(xs)", False),
    ("def greet(name='World'):\n    return 'Hi '+name", False),
]


async def measure(mode):
    tp = fp = tn = fn = tokens = 0
    cost = 0.0
    priced = True
    started = time.perf_counter()
    for code, label in CASES:
        found = [] if mode == "llm" else quality_review(code, "snippet.py")
        if mode != "static":
            extra, usage = await suggest([("snippet.py", code)], found)
            tokens += usage.get("total_tokens", 0)
            priced = priced and "estimated_usd" in usage
            cost += usage.get("estimated_usd", 0)
            found.extend(extra)
        if found and label:
            tp += 1
        elif found:
            fp += 1
        elif label:
            fn += 1
        else:
            tn += 1
    return dict(
        mode=mode,
        samples=len(CASES),
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        precision=tp / max(tp + fp, 1),
        recall=tp / (tp + fn),
        f1=2 * tp / max(2 * tp + fp + fn, 1),
        false_positive_rate=fp / (fp + tn),
        mean_ms=round((time.perf_counter() - started) * 1000 / len(CASES), 3),
        tokens=tokens,
        estimated_usd=round(cost, 6) if priced else None,
    )


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--include-openai",
        action="store_true",
        help="Send synthetic cases to OpenAI twice per case. API charges may apply.",
    )
    args = parser.parse_args()
    if args.include_openai and (
        os.getenv("AI_PROVIDER", "openai") != "openai"
        or not os.getenv("OPENAI_API_KEY")
    ):
        parser.error("Set OPENAI_API_KEY")
    for mode in ["static", "llm", "combined"] if args.include_openai else ["static"]:
        print(json.dumps(asyncio.run(measure(mode))))
