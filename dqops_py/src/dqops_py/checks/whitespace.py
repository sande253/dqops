"""Whitespace Checks — leading/trailing whitespace detection."""
from dataclasses import dataclass
from typing import Any, Dict, List

@dataclass
class WhitespaceCheckResult:
    check_name: str
    passed: bool
    severity: str
    total_count: int
    leading_ws_count: int
    trailing_ws_count: int
    both_ws_count: int
    ws_percent: float
    samples: List[Dict[str, Any]]
    message: str
    def to_dict(self): return self.__dict__

class WhitespaceCheckService:
    def __init__(self, max_ws_percent: float = 0.0, sample_size: int = 1000):
        self.max_ws_percent = max_ws_percent
        self.sample_size = sample_size

    def check_leading_whitespace(self, values: List[Any]) -> WhitespaceCheckResult:
        total = len(values)
        leading = 0
        samples = []
        for i, v in enumerate(values[:self.sample_size]):
            if v is None: continue
            s = str(v)
            if s != s.lstrip():
                leading += 1
                if len(samples) < 5:
                    samples.append({"row": i, "value": repr(s[:30])})
        pct = leading / total * 100 if total > 0 else 0
        passed = pct <= self.max_ws_percent
        sev = "valid" if passed else ("error" if pct > 10 else "warning")
        return WhitespaceCheckResult("whitespace.leading", passed, sev, total, leading, 0, 0, pct, samples, f"{pct:.1f}% have leading whitespace")

    def check_trailing_whitespace(self, values: List[Any]) -> WhitespaceCheckResult:
        total = len(values)
        trailing = 0
        samples = []
        for i, v in enumerate(values[:self.sample_size]):
            if v is None: continue
            s = str(v)
            if s != s.rstrip():
                trailing += 1
                if len(samples) < 5:
                    samples.append({"row": i, "value": repr(s[:30])})
        pct = trailing / total * 100 if total > 0 else 0
        passed = pct <= self.max_ws_percent
        sev = "valid" if passed else ("error" if pct > 10 else "warning")
        return WhitespaceCheckResult("whitespace.trailing", passed, sev, total, 0, trailing, 0, pct, samples, f"{pct:.1f}% have trailing whitespace")

    def check_both_whitespace(self, values: List[Any]) -> WhitespaceCheckResult:
        total = len(values)
        leading = trailing = both = 0
        samples = []
        for i, v in enumerate(values[:self.sample_size]):
            if v is None: continue
            s = str(v)
            has_lead = s != s.lstrip()
            has_trail = s != s.rstrip()
            if has_lead: leading += 1
            if has_trail: trailing += 1
            if has_lead and has_trail: both += 1
            if (has_lead or has_trail) and len(samples) < 5:
                samples.append({"row": i, "value": repr(s[:30]), "leading": has_lead, "trailing": has_trail})
        ws_count = leading + trailing - both
        pct = ws_count / total * 100 if total > 0 else 0
        passed = pct <= self.max_ws_percent
        sev = "valid" if passed else ("error" if pct > 10 else "warning")
        return WhitespaceCheckResult("whitespace.any", passed, sev, total, leading, trailing, both, pct, samples, f"{pct:.1f}% have whitespace issues")

def run_whitespace_check(check_type: str, values: List[Any], **kw) -> WhitespaceCheckResult:
    svc = WhitespaceCheckService(kw.get("max_ws_percent", 0.0), kw.get("sample_size", 1000))
    if check_type == "leading": return svc.check_leading_whitespace(values)
    elif check_type == "trailing": return svc.check_trailing_whitespace(values)
    elif check_type == "any": return svc.check_both_whitespace(values)
    raise ValueError(f"Unknown whitespace check: {check_type}")

