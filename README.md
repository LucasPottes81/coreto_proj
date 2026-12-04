# PreviMorro

Plataforma experimental de previsão de ocorrência de deslizamento em setores de Recife, PE. A base atual permite uma análise descritiva por bairro. A API inicia com a lista de horizontes vazia e retorna nível e score nulos até receber um modelo real avaliado.

- [Relatório da filtragem](docs/auditoria.md)
- [Contrato de dados, treinamento e inferência](docs/contrato.md)

## Frontend React

Execute `npm ci` e `npm run dev` na raiz e abra `http://localhost:5173`. O painel inicia em modo de demonstração.

Para testar o contrato que o painel usa hoje, configure `VITE_API_URL=http://localhost:8000` em `.env.local` e inicie o servidor de exemplo com `python -m uvicorn main:app --app-dir backend-exemplo --port 8000`. Reinicie o Vite após alterar a variável.

O painel consome `GET /setores` do servidor de exemplo. A API PreviMorro usa `POST /predict` para previsões por setor e horizonte, e o modelo experimental por bairro tem um alvo agregado. A interface ainda precisa de uma tela e de um contrato próprios para exibir os scores agregados do modelo.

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

### Experimento por bairro com a base atual

No Prompt de Comando, execute na raiz do projeto:

```bat
.venv\Scripts\python.exe -m previmorro train-neighborhood "data/tabela_de Dados_RMR.csv"
```

O alvo é a presença de pelo menos um registro agregado em `dc_oc_deslizamentos_barreiras` no bairro. Zero significa zero registros na tabela. O comando usa somente bairros de Recife com contagem preenchida e cobertura informada pela Defesa Civil. Usa área, características censitárias e solo como entradas, com cinco partições por blocos espaciais de 0,025 grau.

O comando gera `artifacts/neighborhood-model.joblib` e `artifacts/neighborhood-metrics.json`. As métricas vêm da validação cruzada usada para escolher o modelo. O procedimento não inclui teste independente. O modelo final é ajustado com todos os bairros elegíveis. Seus artefatos ficam separados do endpoint temporal `/predict`.

### Previsão por setor e horizonte

Use o CSV local em `data/snapshot.csv` e o manifesto em `data/manifest.json`, conforme o contrato. O caminho do CSV e o do manifesto são relativos à raiz do projeto. A auditoria também resolve seu CSV de entrada a partir da raiz. O arquivo atual e sua versão filtrada são recusados pelo treinador por falta de dados longitudinais e desfechos verificáveis.

```powershell
& $previPython -m previmorro train data/snapshot.csv --manifest data/manifest.json --horizon 24
```

Repita com `--horizon 48` ou `--horizon 72` quando houver exemplos adequados para cada horizonte. Os resultados ficam em `artifacts/model-24.joblib` e `artifacts/metrics-24.json` por padrão. Reinicie a API para carregar novos artefatos. Carregue apenas arquivos joblib de origem confiável, pois o formato executa código durante a desserialização.

## GitHub Actions

Execute **Actions → Treinar PreviMorro → Run workflow** e selecione o horizonte. O workflow executa os testes, lê `data/snapshot.csv` e `data/manifest.json` do checkout, verifica o manifesto e disponibiliza modelos e métricas como artefatos. A pasta `data/` é ignorada por padrão para proteger dados locais. A execução remota exige que o par de arquivos de treinamento esteja disponível no checkout da referência selecionada. Controle o acesso aos artefatos pelas permissões do repositório.

## Integração meteorológica com a OpenWeather

No arquivo local `.env`, configure `WEATHER_PROVIDER=openweather` e `WEATHER_API_KEY` com uma chave ativa. A URL padrão é `https://api.openweathermap.org`. Teste pelo Prompt de Comando, na raiz do projeto, com coordenadas de exemplo em Recife:

```bat
.venv\Scripts\python.exe -m previmorro weather --lat -8.04 --lon -34.896 --horizon 24
```

O comando aceita 24, 48 e 72 horas. Usa intervalos completos de três horas, começando no primeiro intervalo futuro completo recebido. Se algum intervalo estiver ausente, o acumulado fica nulo. A resposta JSON do provedor informa os horários previstos e o PreviMorro registra o horário de recebimento. A emissão fica nula, pois esse produto não a informa no JSON. [Documentação OpenWeather](https://openweathermap.org/api/forecast5)

A consulta é separada do `POST /predict`. O endpoint de risco continua dependendo de um modelo avaliado e de entradas com a proveniência exigida pelo contrato. A consulta atual não reconstrói boletins históricos para treinamento.
