"""Hide secrets before session text is sent to a model.

This is a safety net based on patterns, not a guarantee.
"""
import re

HIDDEN = "[HIDDEN]"

PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.DOTALL),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),                  # OpenAI, Anthropic
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),  # GitHub
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                      # AWS
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),                 # Google
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),           # Slack
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b"),           # Telegram bot
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}"),
    re.compile(r"[\w.+\-]{1,64}@[\w\-]{1,63}(?:\.[\w\-]{1,63})+"),               # email addresses
]
# user:password@host inside a URL
URL_PASSWORD = re.compile(r"(://[^/\s:@]{1,100}:)[^/\s@]{1,200}(@)")
# PASSWORD=..., "api_key": "...", token: ...
ASSIGNMENT = re.compile(
    r"""(?i)([A-Z0-9_\-]{0,40}(?:password|passwd|secret|token|api[_\-]?key)[A-Z0-9_\-]{0,40}["']?\s*[:=]\s*["']?)"""
    r"""[^\s"',;]{6,}"""
)


def redact(text: str) -> str:
    text = URL_PASSWORD.sub(rf"\1{HIDDEN}\2", text)
    for pattern in PATTERNS:
        text = pattern.sub(HIDDEN, text)
    return ASSIGNMENT.sub(rf"\1{HIDDEN}", text)
