"""Hide secrets before session text is sent to a model.

This is a safety net based on patterns, not a guarantee.
"""
import re

HIDDEN = "[HIDDEN]"

PATTERNS = [
    # PEM keys, and PGP ones ("PRIVATE KEY BLOCK")
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----.*?"
               r"(-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|\Z)", re.DOTALL),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),                  # OpenAI, Anthropic
    re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"),     # Stripe
    re.compile(r"\bhf_[A-Za-z0-9]{30,}"),                      # Hugging Face
    # Kaggle, Groq, Replicate, Vercel, Supabase, Notion, Linear, Figma, Shopify, webhook secrets,
    # Google OAuth, Docker, PlanetScale, DigitalOcean
    re.compile(r"\b(?:KGAT_|gsk_|r8_|vcp_|sbp_|sb_secret_|ntn_|lin_api_|figd_|shp(?:at|ca|pa|ss)_"
               r"|whsec_|GOCSPX-|dckr_pat_|pscale_(?:tkn|pw)_|do[opr]_v1_)[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(?:xai-|pplx-|tvly-(?:dev-|prod-)?)[A-Za-z0-9]{20,}"),  # xAI, Perplexity, Tavily
    re.compile(r"\bpypi-AgE[A-Za-z0-9_\-]{20,}"),             # PyPI
    re.compile(r"\bSG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}"),  # SendGrid
    re.compile(r"\bya29\.[A-Za-z0-9_\-]{20,}"),              # Google access token
    re.compile(r"(?<![\w/:])1//0[A-Za-z0-9_\-]{30,}"),       # Google refresh token
    re.compile(r"\bdapi[0-9a-f]{32}\b"),                     # Databricks
    re.compile(r"\bpat[A-Za-z0-9]{14}\.[0-9a-f]{64}\b"),     # Airtable
    re.compile(r"\bxapp-[A-Za-z0-9\-]{20,}"),                # Slack app
    re.compile(r"(?<=hooks\.slack\.com/services/)[A-Za-z0-9/]{20,}"),
    re.compile(r"(?<=/api/webhooks/)\d+/[A-Za-z0-9_\-]{30,}"),  # Discord
    re.compile(r"\bAGE-SECRET-KEY-1[A-Z0-9]{40,}"),
    re.compile(r"(?<=authtoken )[A-Za-z0-9_\-]{20,}"),       # ngrok
    re.compile(r"\bnpm_[A-Za-z0-9]{30,}"),                     # npm
    re.compile(r"\bglpat-[A-Za-z0-9_\-]{20,}"),                # GitLab
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),  # GitHub
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bA[KS]IA[0-9A-Z]{16}\b"),                      # AWS
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),                 # Google
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),           # Slack
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b"),           # Telegram bot
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}"),
    re.compile(r"(?i)\bbasic\s+[A-Za-z0-9+/]{12,}={0,2}"),     # Authorization: Basic user:password
    re.compile(r"[\w.+\-]{1,64}@[\w\-]{1,63}(?:\.[\w\-]{1,63})+"),               # email addresses
]
# user:password@host inside a URL
URL_PASSWORD = re.compile(r"(://[^/\s:@]{1,100}:)[^/\s@]{1,200}(@)")
# curl -u user:password, mysql -pPASSWORD
COMMAND_PASSWORD = [re.compile(r"((?:\s-u|--user)\s+[^\s:]+:)\S+"),
                    re.compile(r"(\b(?:mysql|mysqldump|mysqladmin)\b[^\n]*?\s-p)(?=\S)[^\s-]\S*")]
# The name of a secret, then what separates it from its value: PASSWORD=, "api_key": , 'pass' => ,
# define('DB_PASSWORD', ...
KEY = (r"""(?i)([A-Z0-9_\-]{0,40}(?:password|passwd|(?<![a-z])pass(?![a-z])|secret|token"""
       r"""|api[_\-]?key|credential|private[_\-]?key)"""
       r"""[A-Z0-9_\-]{0,40}["']?\s*(?:[:=]|=>|(?<=["'])\s*,)\s*""")
# A quoted value may have spaces: hide all of it.
QUOTED_ASSIGNMENT = re.compile(KEY + r"""(["']))[^"'\n]{6,}(?=\2)""")
ASSIGNMENT = re.compile(KEY + r"""["']?)[^\s"',;]{6,}""")
# "my password is ...", "пароль: ..."
SAID_PASSWORD = re.compile(r"(?i)(\b(?:password|пароль)\s*(?:\sis|\sэто|:)\s*)[^\s\"',;]{6,}")


def redact(text: str) -> str:
    text = URL_PASSWORD.sub(rf"\1{HIDDEN}\2", text)
    for pattern in PATTERNS:
        text = pattern.sub(HIDDEN, text)
    for pattern in COMMAND_PASSWORD:
        text = pattern.sub(rf"\1{HIDDEN}", text)
    text = QUOTED_ASSIGNMENT.sub(rf"\1{HIDDEN}", text)
    text = ASSIGNMENT.sub(rf"\1{HIDDEN}", text)
    return SAID_PASSWORD.sub(rf"\1{HIDDEN}", text)


MARGIN = 2000  # characters redacted past a cut, so a secret across the cut is still seen whole


def redact_start(text: str, size: int, shape=lambda part: part) -> str:
    """The redacted start of text, to be cut at size: redacting a whole big file or session is slow.
    Hidden secrets shrink the text, so the window grows until a margin of redacted text is left past
    the cut; a secret cut at the window's end then never reaches what is shown. shape (dropping
    lines, joining whitespace) is applied before the margin is measured."""
    window = size + MARGIN
    while True:
        part = shape(redact(text[:window]))
        if window >= len(text) or len(part) >= size + MARGIN:
            return part
        window *= 2


def has_private_key(text: str) -> bool:
    """A window inside a key block misses its first line, so such text is redacted whole."""
    return "PRIVATE KEY-----" in text or "PRIVATE KEY BLOCK-----" in text


def redact_window(text: str, start: int, size: int) -> str:
    """The redacted text from start, to be cut at size. The lines just before the window are
    redacted with it and then dropped, since a key name there can make the next line a secret."""
    before = text.rfind("\n", 0, max(0, start - MARGIN)) + 1
    skip = text.count("\n", before, start)
    return redact_start(text[before:], size, lambda part: part.split("\n", skip)[-1])
