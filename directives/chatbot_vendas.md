# Diretiva: Chatbot de Vendas — Geração Tech Tecidos

## Objetivo
Atender clientes no Telegram, identificar interesse em tecidos (Canelado, Liganete, Viscolycra ou Lançamentos), coletar dados de lead (nome, telefone) e salvar no banco de dados.

## Entradas
- Mensagem de texto do cliente via Telegram
- Estado atual do usuário (recuperado do banco)

## Ferramentas / Scripts
- `bot.py` → máquina de estados, dispatcher
- `llm.py` → extração de dados (llama-3.1-8b-instant) e geração de resposta/persona Iara (llama-3.3-70b-versatile) via Groq
- `db.py` → persistência
- `scheduler.py` → follow-up e relatório diário

## Fluxo
1. Receber mensagem no webhook `/webhook`
2. Extrair dados com `llm.extract_data()` (nome, telefone, categoria, intenção, produto)
3. Despachar para o handler do estado atual
4. Handler decide próximo estado e mensagem de resposta
5. Respostas fixas do fluxo principal são enviadas diretamente; LLM (`generate_response`) é usado apenas para dúvidas e conversa livre
6. Enviar resposta via Telegram API

## Estados
| Estado              | Condição de saída                        | Próximo estado     |
|---------------------|------------------------------------------|--------------------|
| START               | Sempre                                   | SHOWING_CATEGORIES |
| SHOWING_CATEGORIES  | Categoria identificada                   | CATALOG_SENT       |
| CATALOG_SENT        | Intenção de compra / produto mencionado  | COLLECTING_PRODUCT |
| COLLECTING_PRODUCT  | Produto coletado                         | COLLECTING_NAME    |
| COLLECTING_NAME     | Nome coletado                            | COLLECTING_PHONE   |
| COLLECTING_PHONE    | Telefone válido (10 ou 11 dígitos)       | CONFIRMING         |
| CONFIRMING          | Confirmação positiva                     | COMPLETED          |
| CONFIRMING          | Negação                                  | COLLECTING_NAME    |
| COMPLETED           | Qualquer mensagem nova                   | SHOWING_CATEGORIES |

## Follow-up
- Disparado 5 minutos após CATALOG_SENT
- Executado pelo job `check_followups` (intervalo: 1 minuto)
- Marcado com `followup_sent_at` para não reenviar

## Relatório Diário
- Horário: 20h (America/Sao_Paulo)
- Destinatário: ADMIN_CHAT_ID (variável de ambiente)
- Conteúdo: todos os leads do dia (nome, telefone, produto, categoria)

## Guardrails
- Telefone: validar 10 ou 11 dígitos (somente dígitos)
- Categoria: somente canelado | liganete | viscolycra | lancamentos
- Webhook nunca retorna erro 5xx (trata exceções internamente)
- LLM de extração não usa persona; LLM de resposta não executa lógica

## Edge Cases
- LLM retorna JSON inválido → usa estrutura padrão (tudo null, intent "outro")
- Usuário envia texto sem dados úteis → LLM gera resposta de esclarecimento
- Usuário confirma com dados errados → reseta fluxo (volta a COLLECTING_NAME)
- Catálogo enviado mas usuário quer outra categoria → envia novo catálogo, reseta follow-up
- Despedida detectada → reseta estado para SHOWING_CATEGORIES com mensagem de encerramento

## Outputs
- Mensagem de texto enviada ao usuário
- Lead salvo na tabela `leads` ao confirmar (nome, telefone, produto, categoria)
- Relatório enviado ao admin diariamente
