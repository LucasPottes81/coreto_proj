# PreviMorro

Plataforma experimental de previsão de ocorrência de deslizamento em setores de Recife, PE. A base atual permite uma análise descritiva por bairro. A API inicia com a lista de horizontes vazia e retorna nível e score nulos até receber um modelo real avaliado.

- [Relatório da filtragem](docs/auditoria.md)
- [Contrato de dados, treinamento e inferência](docs/contrato.md)

## Windows e VS Code

Instale o Python 3.12, abra a raiz do projeto no VS Code e execute no PowerShell. Se tiver instalado o Python diretamente em outra pasta, use o caminho do executável no primeiro comando.

```powershell
py -3.12 -m venv .venv
$previPython = ".\.venv\Scripts\python.exe"
& $previPython -m pip install -r requirements.txt
& $previPython -m pip check
Copy-Item .env.example .env
& $previPython -m previmorro audit "data/tabela_de Dados_RMR.csv"
& $previPython -m pytest -q
& $previPython -m previmorro predict examples/predict.json
& $previPython -m uvicorn previmorro.api:app --host 127.0.0.1 --port 8000
```

No VS Code, selecione `.venv\Scripts\python.exe` em **Python: Select Interpreter**. Com a API em execução, a documentação interativa fica em `http://127.0.0.1:8000/docs`. Em outro terminal na raiz:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/model/info
Invoke-RestMethod http://127.0.0.1:8000/predict -Method Post -ContentType application/json -InFile examples/predict.json
```

## Treinamento

Use o CSV local em `data/snapshot.csv` e o manifesto em `data/manifest.json`, conforme o contrato. O caminho do CSV e o do manifesto são relativos à raiz do projeto. A auditoria também resolve seu CSV de entrada a partir da raiz. O arquivo atual e sua versão filtrada são recusados pelo treinador por falta de dados longitudinais e desfechos verificáveis.

```powershell
& $previPython -m previmorro train data/snapshot.csv --manifest data/manifest.json --horizon 24
```

Repita com `--horizon 48` ou `--horizon 72` quando houver exemplos adequados para cada horizonte. Os resultados ficam em `artifacts/model-24.joblib` e `artifacts/metrics-24.json` por padrão. Reinicie a API para carregar novos artefatos. Carregue apenas arquivos joblib de origem confiável, pois o formato executa código durante a desserialização.

## GitHub Actions

Execute **Actions → Treinar PreviMorro → Run workflow** e selecione o horizonte. O workflow executa os testes, lê `data/snapshot.csv` e `data/manifest.json` do checkout, verifica o manifesto e disponibiliza modelos e métricas como artefatos. A pasta `data/` é ignorada por padrão para proteger dados locais. A execução remota exige que o par de arquivos de treinamento esteja disponível no checkout da referência selecionada. Controle o acesso aos artefatos pelas permissões do repositório.

## Integração meteorológica

`weather.py` fornece um contrato de intervalos de precipitação, conversão de unidades, adaptador HTTP com timeout e tentativas limitadas, cache em memória e adaptador simulado. Ao receber a documentação do provedor, implemente as funções que montam a requisição e interpretam a resposta e injete-as em `HTTPWeatherAdapter` com as configurações `WEATHER_PROVIDER`, `WEATHER_API_BASE_URL`, `WEATHER_API_KEY` e `WEATHER_TIMEOUT_SECONDS`.

O consumidor consulta pelas coordenadas do cadastro de setores de Recife, verifica emissão, disponibilidade, validade, cobertura integral do horizonte e condição de dado desatualizado. O endpoint recebe as variáveis já preparadas. A ligação automática entre cadastro, provedor e API depende do contrato meteorológico e do cadastro setorial. A simulação está marcada como demonstração.

