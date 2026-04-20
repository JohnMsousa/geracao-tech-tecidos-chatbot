import re

VALID_CATEGORIES = ("canelado", "liganete", "viscolycra", "lancamentos")


def validate_phone(raw: str) -> str | None:
    """Retorna apenas dígitos se for um telefone brasileiro válido (10 ou 11 dígitos)."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) in (10, 11):
        return digits
    return None


def format_phone(phone: str) -> str:
    """Formata número de telefone para exibição."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) == 11:
        return f"({digits[:2]}) {digits[2:7]}-{digits[7:]}"
    if len(digits) == 10:
        return f"({digits[:2]}) {digits[2:6]}-{digits[6:]}"
    return phone


def detect_category(text: str) -> str | None:
    """Detecta categoria por palavra-chave no texto."""
    lower = text.lower()
    for cat in VALID_CATEGORIES:
        if cat in lower:
            return cat
    return None


def user_confirms(text: str) -> bool:
    """Detecta confirmação positiva."""
    keywords = [
        "sim", "yes", "correto", "certo", "ok", "confirmo", "pode ser",
        "tá certo", "ta certo", "isso", "exato", "perfeito",
        "tá", "ta", "tá bom", "ta bom", "pode", "bora", "confirmado",
        "tudo certo", "está certo", "esta certo", "fechado", "beleza"
    ]
    lower = text.lower().strip()
    return any(k in lower for k in keywords)


def user_denies(text: str) -> bool:
    """Detecta negação / pedido de correção."""
    keywords = ["não", "nao", "errado", "mudar", "alterar", "corrigir", "errei", "errou"]
    lower = text.lower()
    return any(k in lower for k in keywords)


def is_farewell(text: str) -> bool:
    """Detecta despedida por palavras-chave (sem depender do LLM)."""
    keywords = [
        "tchau", "até mais", "ate mais", "até logo", "ate logo",
        "até breve", "ate breve", "flw", "bye", "adeus",
        "depois eu volto", "depois volto", "obrigado", "obrigada",
        "valeu", "falou", "boa noite", "boa tarde"
    ]
    lower = text.lower()
    return any(k in lower for k in keywords)
