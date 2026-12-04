# PreviMorro

O PreviMorro é uma plataforma experimental para analisar registros de deslizamentos em Recife, Pernambuco. Reúne um painel interativo por bairro, um simulador de cenários de chuva e uma API para consulta de scores históricos e futura previsão por setor.

## Problema e objetivos

Registros de ocorrências, características do terreno e dados meteorológicos têm origens e níveis de detalhe diferentes. A base atual é agregada por bairro, o que permite explorar padrões históricos, mas limita a análise de eventos em janelas futuras.

- Organizar e auditar os registros referentes ao município do Recife.
- Exibir padrões históricos por bairro e permitir a exploração de cenários simulados de chuva.
- Avaliar modelos experimentais com métricas reproduzíveis e rastro da versão dos dados.
- Preparar a previsão por setor em horizontes de 24, 48 e 72 horas, conforme a disponibilidade de dados adequados.

## Funcionalidades implementadas

| Funcionalidade | O que está disponível |
| --- | --- |
| Auditoria dos CSVs | Filtragem de Recife pelo código IBGE `2611606`, separação de exclusões, relatório de ausências e SHA-256 da base. |
| Modelo histórico | Comparação de referência simples, regressão logística e Random Forest com validação por blocos geográficos. A execução com o CSV do projeto usou 94 bairros com cobertura e contagem preenchida. |
| Painel e simulador | Busca e mapa esquemático com os 94 bairros pontuados pelo modelo, posicionados pelos centroides do CSV. Em seis bairros há parâmetros de cenário para simular chuva adicional nas três janelas. A simulação altera o cenário visual e o score histórico fica fixo. |
| API | Saúde do serviço, informação sobre modelos, scores por bairro e contrato de previsão temporal. |
| Meteorologia | Consulta à OpenWeather por coordenadas, com acumulados de precipitação prevista em 24, 48 e 72 horas e identificação de janelas incompletas. |
| Reprodutibilidade | Treinamento por linha de comando, testes automatizados e workflow manual para bases temporais disponíveis no checkout. |

O score por bairro estima presença de registro na base agregada. Os níveis do simulador são ilustrativos. A API retorna nível de risco nulo quando não há modelo temporal ou limites calibrados disponíveis.

## Funcionalidades pendentes

- Preparar séries por setor e instante, com identificação geográfica, deslizamentos confirmados e cobertura documentada das janelas sem evento.
- Treinar e avaliar modelos temporais por horizonte e definir os limites de risco em revisão técnica.
- Associar automaticamente os setores às coordenadas e conectar a precipitação meteorológica ao fluxo temporal. Para treinamento com previsão de chuva, são necessários boletins historicamente disponíveis no instante de análise.
- Ampliar a cobertura do simulador conforme houver parâmetros de cenário para mais bairros.

## Tecnologias e arquitetura

| Camada | Tecnologias | Responsabilidade |
| --- | --- | --- |
| Interface | React, Vite, JavaScript e CSS | Mapa, lista de bairros, busca e controles do simulador. |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic e pydantic-settings | Configuração, validação de entradas e entrega dos scores. |
| Dados e modelos | pandas, NumPy, GeoPandas, Shapely, scikit-learn e joblib | Leitura, auditoria geográfica, preparação, treinamento, avaliação e persistência. |
| Meteorologia | HTTPX e OpenWeather | Consulta e normalização de intervalos previstos de precipitação. |
| Verificação | pytest e GitHub Actions | Testes locais e workflow manual de treinamento temporal. |

O treinamento lê o CSV local e grava o modelo e as métricas em `artifacts/`. Na inicialização, a FastAPI carrega o modelo por bairro e confere se o hash do CSV corresponde ao usado no treinamento. O React consulta `/api/neighborhoods`; o proxy do Vite encaminha a requisição ao backend. A consulta meteorológica funciona por linha de comando e o treinamento temporal segue um contrato próprio.

| Endpoint | Uso |
| --- | --- |
| `GET /health` | Verifica se a API está respondendo. |
| `GET /neighborhoods` | Entrega versão do modelo, nomes, centroides e scores históricos. |
| `GET /model/info` | Lista os modelos temporais avaliados disponíveis. |
| `POST /predict` | Recebe setor, instante, horizonte e entradas temporais. |

## Pré-requisitos

- Python 3.12, Node.js 22 e npm.
- CSV local `data/tabela_de Dados_RMR.csv`, ou uma cópia do mesmo esquema no caminho configurado. O CSV e os modelos treinados ficam fora do Git. Consulte o [relatório da auditoria](docs/auditoria.md) para o esquema e a origem da base.
- Chave OpenWeather apenas para consultar meteorologia.

## Instalação e execução no Windows

Abra o **Prompt de Comando (cmd)** na raiz do repositório. No VS Code, selecione `.venv\Scripts\python.exe` como interpretador Python após criar o ambiente.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
npm ci
copy .env.example .env
```

Se já tiver um `.env`, mantenha seus valores e complete somente os campos necessários. Com o CSV na pasta `data/`, rode:

```bat
.venv\Scripts\python.exe -m previmorro audit "data/tabela_de Dados_RMR.csv"
.venv\Scripts\python.exe -m previmorro train-neighborhood "data/tabela_de Dados_RMR.csv"
.venv\Scripts\python.exe -m uvicorn previmorro.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal, na raiz:

```bat
npm run dev
```

Abra o [painel local](http://localhost:5173/) ou a [documentação da API](http://127.0.0.1:8000/docs). Se treinar novamente o modelo, reinicie a API para carregar o novo artefato.

### Variáveis de ambiente

Preencha as variáveis do backend em `.env`. O Vite lê `PREVIMORRO_BACKEND_URL` do ambiente do terminal antes de iniciar.

| Variável | Valor padrão e finalidade |
| --- | --- |
| `ARTIFACT_DIR` | `artifacts`. Diretório de leitura e escrita dos modelos. |
| `NEIGHBORHOOD_CSV` | `data/tabela_de Dados_RMR.csv`. CSV de inferência por bairro, relativo à raiz do projeto. |
| `WEATHER_PROVIDER` | `openweather`. Provedor para o comando de meteorologia. |
| `WEATHER_API_BASE_URL` | `https://api.openweathermap.org`. URL base do provedor. |
| `WEATHER_API_KEY` | Vazia. Preencha com a chave ativa apenas no ambiente local. |
| `WEATHER_TIMEOUT_SECONDS` | `10`. Timeout de requisições meteorológicas. |
| `PREVIMORRO_BACKEND_URL` | `http://127.0.0.1:8000`. Destino do proxy do Vite. |

Por exemplo, se a API estiver na porta 8001, execute `set PREVIMORRO_BACKEND_URL=http://127.0.0.1:8001` no `cmd` antes de `npm run dev`. Em produção, encaminhe `/api/*` para a FastAPI removendo o prefixo `/api`.

### Meteorologia, testes e build

Com a chave configurada, a consulta abaixo retorna o acumulado da primeira janela futura completa disponível. [Documentação da OpenWeather](https://openweathermap.org/api/forecast5)

```bat
.venv\Scripts\python.exe -m previmorro weather --lat -8.04 --lon -34.896 --horizon 24
.venv\Scripts\python.exe -m pytest -q
npm run build
```

### Treinamento temporal e GitHub Actions

Quando houver dados compatíveis com o [contrato de treinamento e inferência](docs/contrato.md), forneça `data/snapshot.csv` e `data/manifest.json` e execute:

```bat
.venv\Scripts\python.exe -m previmorro train data/snapshot.csv --manifest data/manifest.json --horizon 24
```

Repita com `--horizon 48` ou `--horizon 72` para bases que suportem esses horizontes. O workflow manual **Treinar PreviMorro** exige que os dois arquivos estejam disponíveis no checkout da referência selecionada. Ele publica o modelo e as métricas como artefatos da execução. Use apenas arquivos joblib de origem confiável.

## Equipe

A tabela registra as contribuições identificáveis no histórico do repositório. Os dados acadêmicos pendentes precisam da confirmação da equipe.

| Nome completo ou identificação no Git | Matrícula | Principais contribuições |
| --- | --- | --- |
| Lucas Pottes (nome registrado no Git) | 01402626 | Backend, treinamento, OpenWeather e integração com o frontend. |
| Kayo Vinicius | 01590486 | Estrutura inicial do repositório e implementação inicial do frontend. |
| Matheus Campelo | 01429814 | Pesquisa, coleta de dados e ETL |
| Guilherme Guedes | 01614628 | Pesquisa, coleta de dados e ETL |
| Wendell de Santana | 01634820 | Integração com OpenWeather, repartição do modelo |



## Sistema publicado

URL pública de deploy pendente de confirmação. Para conferir o projeto em execução, use o [painel local](http://localhost:5173/) após iniciar a API e o Vite.
