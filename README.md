# Chatbot Iara — Geração Tech Tecidos

## Nome do projeto e objetivo

**Iara** é um chatbot de atendimento e captação de leads para a loja **Geração Tech Tecidos**, funcionando diretamente no Telegram. O objetivo é simples: quando um cliente entra em contato, a Iara apresenta os catálogos de tecidos, entende o interesse do cliente, coleta os dados de contato (nome e telefone) e salva tudo no banco de dados para que a equipe de vendas possa fazer o acompanhamento. Tudo isso acontece em uma conversa natural, sem o cliente perceber que está seguindo um fluxo estruturado.

---

## Descrição da solução

### Como funciona na prática

O cliente manda uma mensagem no Telegram. A Iara responde como se fosse uma vendedora real — apresenta as categorias disponíveis (Canelado, Liganete, Viscolycra e Lançamentos), envia o link do catálogo da categoria que o cliente escolheu, pergunta qual produto agradou, coleta nome e telefone, e ao final confirma os dados antes de registrar o lead.

O diferencial está em como a IA é usada: ela não controla o fluxo (isso poderia gerar inconsistências), mas executa duas tarefas específicas onde realmente agrega valor:

1. **Extração de dados** — a IA lê a mensagem do cliente e identifica se já veio nome, telefone, categoria ou produto mencionado, preenchendo os campos automaticamente. Assim o cliente não precisa responder uma pergunta de cada vez em ordem; se ele mandar "oi, sou o Carlos, quero ver o canelado", a Iara já pega o nome e a categoria.

2. **Geração de respostas** — para situações abertas (dúvidas, perguntas fora do fluxo, conversa livre), a IA responde com a personalidade da Iara: simpática, direta, sem enrolação e sem inventar informações sobre produtos que não conhece.

### Máquina de estados

A lógica de negócio é determinística — o bot sabe exatamente em que etapa está e o que precisa acontecer para avançar:

```
Início → Mostrando categorias → Catálogo enviado → Coletando produto
       → Coletando nome → Coletando telefone → Confirmando → Concluído
```

Isso garante que o fluxo de captação de leads seja confiável, mesmo que a IA eventualmente produza uma resposta criativa ou inesperada.

### Automações

Além do atendimento em si, o sistema roda dois jobs automáticos em segundo plano:

- **Follow-up:** se o cliente recebeu o catálogo mas não interagiu nos próximos 5 minutos, a Iara manda uma mensagem perguntando se conseguiu acessar — gerada pela IA para soar natural.
- **Relatório diário:** todo dia às 20h o bot envia para o admin uma lista com todos os leads capturados no dia, com nome, telefone, produto e categoria de interesse.

### Stack utilizada

- Python 3.11
- Telegram Bot API
- Groq API (Llama 3.1 8B para extração, Llama 3.3 70B para respostas)
- FastAPI
- SQLite + SQLAlchemy
- APScheduler

---

## Como a IA Generativa foi aplicada

A IA foi usada em dois pontos específicos do projeto:

**Problema 1: entender mensagens livres**
Clientes não falam de forma estruturada. Um pode digitar "canelado", outro pode escrever "queria ver aquele tecido canelado que tem". Sem IA, seria necessário um monte de regex e condicionais para tentar cobrir as variações. Com a IA de extração, uma única chamada de API consegue identificar intenção, categoria, produto e dados pessoais de qualquer mensagem, devolvendo um JSON limpo para a lógica do bot.

**Problema 2: responder dúvidas fora do script**
Todo fluxo de vendas tem momentos em que o cliente pergunta algo não previsto. A Iara usa a IA para responder essas situações mantendo a personalidade da marca — sem sair do assunto, sem inventar produtos, sem parecer um robô lendo de um manual.

O modelo menor (Llama 3.1 8B) foi escolhido para extração porque a tarefa é objetiva e latência importa. O modelo maior (Llama 3.3 70B) fica responsável pelas respostas em linguagem natural, onde a qualidade faz diferença para a experiência do cliente.

---

## Evidências de funcionamento

O projeto pode ser rodado de duas formas:

**Modo polling (local, sem servidor):**

```bash
pip install -r requirements.txt
# configure o .env com TELEGRAM_TOKEN e GROQ_API_KEY
python polling.py
```

**Modo webhook (produção com FastAPI):**

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
# depois chamar GET /set-webhook para registrar o webhook no Telegram
```

Para ver os leads salvos no banco:

```bash
python ver_leads.py
```

### Fluxo completo de uma conversa

```
Cliente: oi
  Iara: Olá! Sou a Iara, da Geração Tech Tecidos 😊 Em que posso ajudar você hoje?

Cliente: quero ver canelado
  Iara: Aqui está o catálogo de Canelado 🧵
        🔗 https://www.pontodotecido.com.br/malhas/canelados

Cliente: gostei de um tecido aqui, quero comprar
  Iara: Qual produto você gostou? 😊

Cliente: aquele canelado listrado
  Iara: Para finalizar, qual é o seu nome?

Cliente: João Silva
  Iara: Ótimo! Me passa seu telefone com DDD? 📞

Cliente: 11 98765-4321
  Iara: Perfeito! Confirma os dados abaixo?
        👤 Nome: João Silva
        📞 Telefone: (11) 98765-4321
        🛍️ Produto: aquele canelado listrado
        🏷️ Categoria: Canelado
        Está tudo certo? (sim / não)

Cliente: sim
  Iara: Pedido registrado! Nossa equipe vai entrar em contato em breve. Obrigada! 🙌
```

---

## Repositório

https://github.com/JohnMsousa/geracao-tech-tecidos-chatbot
