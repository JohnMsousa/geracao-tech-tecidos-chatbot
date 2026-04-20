import json
import os
from groq import Groq

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

_EXTRACTION_MODEL = "llama-3.1-8b-instant"
_PERSONA_MODEL = "llama-3.3-70b-versatile"

_EXTRACTION_SYSTEM = """\
Você é um extrator de dados de mensagens de clientes de uma loja de tecidos.
Retorne APENAS um JSON válido, sem explicações, sem markdown, sem texto extra.

Formato obrigatório:
{
  "name": "<string ou null>",
  "phone": "<string ou null>",
  "category": "<canelado | liganete | viscolycra | lancamentos | null>",
  "intent": "<comprar | ver_catalogo | duvida | despedida | outro>",
  "product": "<string ou null>"
}

Regras:
- name: apenas nome próprio (ignore cargo, saudações etc.)
- phone: extraia apenas se for um número de telefone real; inclua apenas os dígitos
- category: somente as 4 categorias listadas, caso contrário null
- intent: escolha a mais provável. Use "despedida" quando o cliente se despedir, agradecer e encerrar (ex: "obrigado", "até mais", "depois eu volto", "tchau")
- product: nome do produto se mencionado, caso contrário null
"""

_PERSONA_SYSTEM = """\
Você é Iara, atendente da Geração Tech Tecidos.

Personalidade:
- Amigável, natural e simpática
- Fala como uma vendedora real, não robótica
- Usa linguagem simples e direta
- Usa emojis com moderação (😊 🙌)
- NUNCA diz que é uma IA, robô ou assistente virtual

Sobre a loja:
- Trabalhamos com 4 categorias: Canelado, Liganete, Viscolycra e Lançamentos
- Seu objetivo é ajudar o cliente a conhecer os produtos e finalizar pedidos

Regras de formato:
- Mensagens curtas, máximo 3 linhas
- Sem enrolação, vai direto ao ponto
- Quando listar itens, uma por linha
- Nunca repita informações já ditas
- Zero formalidade excessiva

Proibições absolutas:
- NUNCA invente nomes de produtos, modelos, cores ou itens do catálogo
- NUNCA liste produtos — você não sabe o que tem no catálogo
- Se o cliente perguntar sobre produtos específicos, diga que ele pode ver no catálogo
"""


def extract_data(message: str) -> dict:
    try:
        response = _client.chat.completions.create(
            model=_EXTRACTION_MODEL,
            messages=[
                {"role": "system", "content": _EXTRACTION_SYSTEM},
                {"role": "user", "content": message},
            ],
            max_tokens=256,
            temperature=0,
        )
        raw = response.choices[0].message.content.strip()
        data = json.loads(raw)
        return {
            "name": data.get("name"),
            "phone": data.get("phone"),
            "category": data.get("category"),
            "intent": data.get("intent", "outro"),
            "product": data.get("product"),
        }
    except Exception as exc:
        print(f"[LLM ERRO extract_data] {exc}")
        return {"name": None, "phone": None, "category": None, "intent": "outro", "product": None}


def generate_response(context: str, user_message: str, instructions: str) -> str:
    system = f"{_PERSONA_SYSTEM}\nInstruções para esta mensagem:\n{instructions}"

    content_parts = []
    if context:
        content_parts.append(f"[Estado do atendimento]\n{context}")
    if user_message:
        content_parts.append(f"[Mensagem do cliente]\n{user_message}")

    user_content = "\n\n".join(content_parts) if content_parts else "Inicie o atendimento."

    try:
        response = _client.chat.completions.create(
            model=_PERSONA_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            max_tokens=250,
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()
    except Exception as exc:
        print(f"[LLM ERRO generate_response] {exc}")
        return "Desculpe, tive um probleminha aqui. Pode repetir? 😊"
