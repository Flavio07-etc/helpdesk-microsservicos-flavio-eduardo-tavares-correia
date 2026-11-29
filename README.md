# HelpDesk TI · microsserviços

> 🎥 **Vídeo de demonstração:** _cole aqui o link do vídeo (YouTube não listado ou Google Drive)_

Sistema de chamados de TI em **Python + FastAPI**, separado em **microsserviços**. Parte do
[monólito do professor](https://github.com/prof-filipecavalcante/helpdesk-ti) e mantém todas as
funcionalidades: login com perfis, cadastro de usuários e equipamentos, chamados com prazo (SLA),
atribuição, status, comentários, notificações e painel.

## Arquitetura

```mermaid
flowchart TB
    Tela[Tela do HelpDesk] --> Gateway[API Gateway :8000]
    Gateway --> SU[Serviço de Usuários]
    Gateway --> SI[Serviço de Inventário]
    Gateway --> SC[Serviço de Chamados<br/>inclui as notificações]
    SC -->|HTTP + token do usuário| SU
    SC -->|HTTP + token do usuário| SI
    SU --> BU[(Banco de usuários)]
    SI --> BI[(Banco de inventário)]
    SC --> BC[(Banco de chamados)]
```

| Serviço | Pasta | Responsabilidade | Banco |
|---|---|---|---|
| **Gateway** | `gateway/` | Único ponto de entrada (porta 8000): entrega a tela, encaminha cada rota ao serviço certo e mostra a saúde dos serviços em `/saude` | — |
| **Usuários** | `usuarios/` | Cadastro de usuários, login e emissão do token JWT | `usuarios_dados` |
| **Inventário** | `inventario/` | Cadastro de equipamentos | `inventario_dados` |
| **Chamados** | `chamados/` | Chamados, SLA, atribuição, status, comentários, painel e notificações | `chamados_dados` |

Cada serviço é um projeto próprio (código, `Dockerfile`, dependências e testes), roda no seu contêiner e
**pode ser iniciado sozinho**: nenhum deles chama outro durante a inicialização.

## Como rodar

Precisa de **Docker Desktop** (ou Docker + Compose).

```bash
docker compose up --build
```

É só isso: não precisa criar nenhum arquivo antes. Quando `docker compose ps` mostrar os contêineres
`gateway`, `usuarios`, `inventario` e `chamados` como `healthy`, abra **http://localhost:8000**.
(O contêiner `segredo` roda uma vez e termina; ele só aparece em `docker compose ps -a`, como `Exited (0)`.)

**Segredo dos tokens (`JWT_SEGREDO`).** Os três serviços precisam do mesmo segredo para conferir o token de login.
Ele nunca fica no código nem no repositório:

- se existir um arquivo `.env` com `JWT_SEGREDO=...` (veja `.env.example`), esse valor é usado;
- se não existir, o Compose gera um segredo aleatório na primeira vez e o guarda num volume (`segredo`).

Com `docker compose down -v` os volumes são apagados e um segredo novo é gerado; quem estava logado precisa entrar de novo.

### Contas de acesso

Todas usam a senha **`Helpdesk2026`** (ou o valor de `SENHA_EXEMPLO` no `.env`).

| E-mail | Perfil | O que pode fazer |
|---|---|---|
| `admin@empresa.com` | Administrador | Tudo, inclusive cadastrar usuários |
| `carla@empresa.com` | Técnica | Ver todos os chamados, atribuir, resolver e cadastrar equipamentos |
| `diego@empresa.com` | Técnico | O mesmo que a Carla |
| `ana@empresa.com` | Solicitante | Abrir chamados e ver só os próprios |
| `bruno@empresa.com` | Solicitante | O mesmo que a Ana |

Os dados de exemplo só são criados com `DADOS_EXEMPLO=1` (o padrão) e só na primeira vez, com os bancos vazios.
Para recomeçar do zero: `docker compose down -v` (apaga os volumes).

### Conferindo que está tudo certo

```bash
docker compose ps                       # só o gateway mostra a porta 8000
curl http://localhost:8000/saude        # situação de cada serviço
docker volume ls                        # um volume (um banco) por serviço, mais o do segredo
docker compose exec usuarios ls -l /dados     # o arquivo de banco deste serviço
```

### Testando a falha de um serviço

```bash
docker compose stop inventario
# Usuários e chamados continuam funcionando. Abrir chamado COM equipamento devolve 503
# com uma mensagem clara; abrir chamado SEM equipamento continua funcionando.
docker compose start inventario
```

## Testes

Cada serviço tem os seus testes, e o GitHub Actions roda os quatro em paralelo a cada envio.

```bash
pip install -r chamados/requirements-dev.txt -r usuarios/requirements-dev.txt   # as versões são as mesmas

# Linux / macOS / Git Bash
for s in gateway usuarios inventario chamados; do (cd $s && pytest -q); done

# Windows (PowerShell)
foreach ($s in "gateway","usuarios","inventario","chamados") { Push-Location $s; pytest -q; Pop-Location }
```

Os testes rodam **dentro da pasta de cada serviço** (cada um tem o seu pacote `app`). Os testes de
Chamados trocam os serviços de Usuários e de Inventário por serviços de mentira, o que permite
testar também as falhas (fora do ar, lento, erro 500).

| Serviço | O que os testes cobrem |
|---|---|
| Usuários | Cadastro, login, bloqueio por tentativas (por e-mail e IP), token falso/vencido/`alg: none`, senha com hash, permissões |
| Inventário | Cadastro e consulta, **o token é conferido aqui também** (adulterado, outro segredo, `alg: none`, perfil inventado), permissões |
| Chamados | SLA, atribuição, transições de status, comentários, painel, permissões por perfil, **falhas dos outros serviços (503)** e repasse do token |
| Gateway | Rota certa para cada serviço, só `Authorization` e `Content-Type` seguem, 503/504, `/saude`, cabeçalhos de segurança da tela |

### Rodando um serviço sozinho (sem Docker)

```bash
cd usuarios
pip install -r requirements-dev.txt
export JWT_SEGREDO="..."                  # 32+ caracteres, o mesmo nos serviços. PowerShell: $env:JWT_SEGREDO="..."
uvicorn app.main:app --port 8001          # Swagger em http://localhost:8001/docs
```

Para o Chamados, aponte para os outros: `USUARIOS_URL=http://localhost:8001` e `INVENTARIO_URL=http://localhost:8002`.

## Rotas (todas pelo gateway, `http://localhost:8000`)

Todas exigem login, exceto `/auth/login` e `/saude`. As regras de perfil são as mesmas do monólito.

| Método | Rota | Serviço |
|---|---|---|
| POST | `/auth/login` | Usuários |
| GET | `/auth/eu` | Usuários |
| POST / GET | `/usuarios` | Usuários |
| GET | `/usuarios/{id}` | Usuários |
| POST / GET | `/ativos` | Inventário |
| GET | `/ativos/{id}` | Inventário |
| POST / GET | `/chamados` | Chamados |
| GET | `/chamados/painel` | Chamados |
| GET | `/chamados/{id}` | Chamados |
| PATCH | `/chamados/{id}/atribuir` | Chamados |
| PATCH | `/chamados/{id}/status` | Chamados |
| POST | `/chamados/{id}/comentarios` | Chamados |
| GET | `/notificacoes` | Chamados |
| GET | `/saude` | Gateway |

## Decisões

1. **Um repositório, uma pasta por serviço.** Fica fácil de rodar e de avaliar, e cada pasta continua sendo um projeto independente. Por isso o código de conferência do token aparece em mais de um serviço: compartilhar uma biblioteca criaria um acoplamento entre eles.
2. **Um banco por serviço (SQLite, um volume por serviço).** Nenhum serviço lê ou grava no banco de outro. As chaves estrangeiras entre serviços foram removidas: em Chamados, `solicitante_id`, `tecnico_id`, `ativo_id` e `autor_id` viraram números comuns. Quem confere se existem é a chamada HTTP.
3. **Chamados confere técnico e equipamento por HTTP** (`GET /usuarios/{id}` e `GET /ativos/{id}`), com **tempo limite de 3 s**. Se o outro serviço estiver fora do ar, lento ou responder com erro, Chamados devolve **503** com uma mensagem clara (e `Retry-After`) e não grava nada pela metade. Listar, ver, comentar e o painel não dependem dos outros serviços e continuam funcionando.
4. **Login em um serviço só, token conferido em todos.** Usuários emite o JWT; os três serviços o conferem com o mesmo `JWT_SEGREDO` (assinatura, validade, emissor e algoritmo fixo). Chamados e Inventário usam o `sub` (id) e o `perfil` que estão dentro do token, sem consultar o banco de usuários.
5. **O token do usuário é repassado** (`Authorization`) nas chamadas entre serviços, então o outro serviço também confere quem está pedindo.
6. **Gateway simples em FastAPI + httpx.** Entrega a tela e repassa as rotas pelo primeiro pedaço do caminho. Só `Authorization` e `Content-Type` seguem para os serviços, e só alguns cabeçalhos voltam. O gateway grava o IP real do cliente em `X-Forwarded-For` (descartando o que o cliente mandou) para o bloqueio de tentativas de login continuar valendo por pessoa. Ele não decide permissões: isso é de cada serviço.
7. **Só o gateway fica exposto.** Apenas ele publica porta (`127.0.0.1:8000`). Os serviços ficam numa rede `interna` do Docker marcada como `internal: true`, sem acesso à internet nem ao computador. Os contêineres mantêm as proteções do monólito (usuário sem privilégios, sistema de arquivos somente leitura, sem capacidades extras).
8. **Segredo fora do código, mas sem passo manual.** O `JWT_SEGREDO` vem do `.env` quando ele existe. Sem `.env`, um contêiner de uso único (`segredo`) gera um segredo aleatório na primeira execução e o guarda num volume que os três serviços leem (somente leitura). Assim `docker compose up --build` funciona num clone novo e o segredo continua fora do código. Os serviços recusam subir sem segredo de pelo menos 32 caracteres. No monólito, um segredo aleatório era criado a cada início; aqui isso quebraria o sistema, porque cada serviço teria um segredo diferente.
9. **Notificações ficam dentro do serviço de Chamados** (mesma tabela e mesma rota `/notificacoes` de antes). Os requisitos pedem três serviços, e as notificações nascem de eventos de chamados. Os eventos em fila, com um serviço de Notificações separado, são o bônus e **não foram implementados nesta versão**.
10. **Dados de exemplo com ids combinados.** Como Chamados não acessa os outros bancos, os chamados de exemplo usam ids fixos criados pelos serviços de Usuários e de Inventário (isso está comentado nos arquivos `dados_exemplo.py`).

## Segurança (o que o monólito já tinha e continua valendo)

- Todo serviço confere o token antes de responder; sem token, 401.
- Permissões por perfil: o solicitante só vê os próprios chamados (de outra pessoa, 404) e as próprias notificações; só técnico e administrador atribuem e resolvem; só administrador cria usuários.
- Solicitante e autor do comentário vêm do token; campos extras no corpo são recusados.
- Senhas com hash scrypt e sal; bloqueio após 5 tentativas erradas; mesma mensagem para e-mail inexistente e senha errada.
- Limite de 64 KB no corpo (gateway e serviços), limites de tamanho nos campos, tela com escape de HTML e CSP.
- Dependências fixas, `pip-audit` e Dependabot por serviço.

## O que mudou em relação ao monólito

**Melhorou**
- Cada parte pode ser publicada, escalada e ter problema sozinha: com o Inventário fora do ar, o resto do sistema segue de pé.
- Cada time pode ter o seu código, o seu banco e os seus testes.

**Ficou mais difícil**
- Agora há uma **rede no meio**: toda chamada entre serviços pode demorar ou falhar, então foi preciso tempo limite, erro 503 e testes de falha.
- Não existe mais transação nem chave estrangeira entre serviços: a consistência (por exemplo, um técnico que deixa de existir) passa a ser responsabilidade do código.
- Mais coisas para subir e conferir: quatro contêineres, três bancos, um segredo compartilhado.

## Limitações conhecidas

- **Perfil dentro do token:** se um usuário for desativado ou trocar de perfil, os serviços de Chamados e Inventário só percebem quando o token expira (`TOKEN_MINUTOS`, 60 por padrão). O monólito consultava o banco a cada requisição.
- O bloqueio de tentativas de login fica em memória, no serviço de Usuários. Com várias instâncias dele, seria preciso um armazenamento compartilhado (por exemplo, Redis).
- SQLite serve para a aula; em produção, use um banco gerenciado (PostgreSQL) por serviço, com backup, e HTTPS na frente do gateway.
- Não há eventos em fila (bônus).


# HelpDesk TI — Arquitetura em Microsserviços

> **Vídeo de demonstração (4 a 6 min):** [https://youtube.com/shorts/xpHaKfLuKsY?feature=share, https://youtube.com/shorts/PEVfpmc9nO8]

Transformação do monólito **HelpDesk TI** em uma arquitetura distribuída composta por **API Gateway**, **Usuários**, **Inventário** e **Chamados**, mantendo todas as funcionalidades, regras de negócio, permissões e segurança.

---

## Arquitetura do Sistema

```mermaid
flowchart LR
    Cliente["Navegador / Cliente HTTP"] -->|":8000 (única porta exposta)"| Gateway["API Gateway\n(FastAPI)"]

    subgraph RedeInterna["Rede Interna Isolada (internal: true)"]
        Gateway -->|"Proxy HTTP + Authorization"| Usuarios["Serviço de Usuários\n(FastAPI)"]
        Gateway -->|"Proxy HTTP + Authorization"| Inventario["Serviço de Inventário\n(FastAPI)"]
        Gateway -->|"Proxy HTTP + Authorization"| Chamados["Serviço de Chamados\n(FastAPI)"]

        Chamados -->|"HTTP + Timeout\n(GET /usuarios/{id}, Bearer)"| Usuarios
        Chamados -->|"HTTP + Timeout\n(GET /ativos/{id}, Bearer)"| Inventario

        Usuarios --- DB_Usuarios[("SQLite\nusuarios_dados")]
        Inventario --- DB_Inventario[("SQLite\ninventario_dados")]
        Chamados --- DB_Chamados[("SQLite\nchamados_dados")]
    end

    Segredo["Serviço Segredo\n(network_mode: none)"] -.->|"Volume /segredo (:ro)\nJWT_SEGREDO"| Usuarios
    Segredo -.->|"Volume /segredo (:ro)\nJWT_SEGREDO"| Inventario
    Segredo -.->|"Volume /segredo (:ro)\nJWT_SEGREDO"| Chamados