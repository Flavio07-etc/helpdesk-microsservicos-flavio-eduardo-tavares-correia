"""HelpDesk TI · API Gateway.

Único ponto de entrada do sistema (porta 8000). Faz três coisas:
1. entrega a tela (index.html, app.js, estilo.css);
2. encaminha cada rota da API para o serviço certo (Usuários, Inventário ou Chamados);
3. mostra em /saude quais serviços estão no ar.

O gateway NÃO decide quem pode o quê: ele repassa o cabeçalho Authorization e cada serviço
confere o token e as permissões por conta própria.
"""
import asyncio
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from app.config import (
    ROTAS, SERVICOS, TAMANHO_MAXIMO_REQUISICAO, TIMEOUT_SAUDE_SEGUNDOS, TIMEOUT_SEGUNDOS,
)
from app.seguranca_http import CabecalhosDeSeguranca

WEB = Path(__file__).parent / "web"

# Só estes cabeçalhos do cliente seguem para os serviços (nada de cookies nem cabeçalhos soltos)
CABECALHOS_QUE_SEGUEM = ("authorization", "content-type")
# Só estes cabeçalhos da resposta do serviço voltam para o cliente
CABECALHOS_QUE_VOLTAM = ("content-type", "cache-control", "www-authenticate", "retry-after")

app = FastAPI(title="HelpDesk TI · Gateway", version="3.0.0", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CabecalhosDeSeguranca)


def criar_cliente() -> httpx.AsyncClient:
    """Cliente HTTP com tempo limite. Os testes trocam esta função por serviços de mentira."""
    return httpx.AsyncClient(timeout=TIMEOUT_SEGUNDOS)


# ---------- tela ----------

@app.get("/", include_in_schema=False)
def tela_inicial():
    return FileResponse(WEB / "index.html")


@app.get("/app.js", include_in_schema=False)
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/estilo.css", include_in_schema=False)
def estilo():
    return FileResponse(WEB / "estilo.css", media_type="text/css")


# ---------- saúde ----------

async def _situacao(cliente: httpx.AsyncClient, url: str) -> str:
    try:
        resposta = await cliente.get(f"{url}/saude", timeout=TIMEOUT_SAUDE_SEGUNDOS)
    except httpx.HTTPError:
        return "fora do ar"
    return "ok" if resposta.status_code == 200 else "com erro"


@app.get("/saude")
async def saude():
    """O gateway está no ar (se respondeu, está) e mostra a situação de cada serviço."""
    async with criar_cliente() as cliente:
        situacoes = await asyncio.gather(*(_situacao(cliente, url) for url in SERVICOS.values()))
    servicos = dict(zip(SERVICOS, situacoes))
    geral = "ok" if all(s == "ok" for s in servicos.values()) else "degradado"
    return {"status": geral, "servicos": servicos}


# ---------- encaminhamento da API (deve ser a última rota) ----------

@app.api_route("/{caminho:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
async def encaminhar(caminho: str, request: Request):
    segmentos = caminho.split("/")
    destino = ROTAS.get(segmentos[0])
    if destino is None or ".." in segmentos:
        return JSONResponse(status_code=404, content={"detail": "Rota inexistente."})

    corpo = await request.body()
    if len(corpo) > TAMANHO_MAXIMO_REQUISICAO:
        return JSONResponse(status_code=413, content={"detail": "Requisição grande demais."})

    cabecalhos = {nome: request.headers[nome] for nome in CABECALHOS_QUE_SEGUEM if nome in request.headers}
    # O IP real do cliente é gravado aqui (e o que o cliente mandou é descartado), porque o
    # serviço de Usuários usa o IP no bloqueio de tentativas de login.
    cabecalhos["x-forwarded-for"] = request.client.host if request.client else "-"

    try:
        async with criar_cliente() as cliente:
            resposta = await cliente.request(
                request.method, f"{destino}/{quote(caminho, safe='/')}",
                params=request.query_params.multi_items(), content=corpo, headers=cabecalhos,
            )
    except httpx.TimeoutException:
        return JSONResponse(status_code=504, content={"detail": "O serviço demorou demais para responder."})
    except httpx.HTTPError:
        return JSONResponse(
            status_code=503, headers={"Retry-After": "5"},
            content={"detail": "Serviço indisponível no momento. Tente de novo em instantes."},
        )

    devolver = Response(content=resposta.content, status_code=resposta.status_code)
    for nome in CABECALHOS_QUE_VOLTAM:
        if nome in resposta.headers:
            devolver.headers[nome] = resposta.headers[nome]
    return devolver
