# Contrato de dados, treinamento e inferência

## Unidade e alvo

Uma linha por `sector_id`, `analysis_at` e `horizon_hours`. O setor deve pertencer ao cadastro geográfico de Recife usado para gerar o snapshot. A API exige o código municipal, aceita o identificador informado pelo chamador e ainda depende de um cadastro para conferir sua correspondência com um setor real.

| Campo do CSV | Definição |
| --- | --- |
| `cd_municipio` | Código textual IBGE `2611606`. O treinador retém esse código. |
| `sector_id` | Identificador estável, textual e não vazio. |
| `analysis_at` | ISO 8601 com fuso, convertido para UTC na divisão. |
| `horizon_hours` | 24, 48 ou 72. Modelos e avaliações separados. |
| `episode_id` | Identificador global de episódio de chuva ou bloco seco, compartilhado pelos setores no mesmo episódio. |
| `confirmed_landslide` | 1 para evento confirmado em `(analysis_at, analysis_at + horizonte]`, 0 para janela integralmente coberta por vigilância verificada sem evento confirmado. |
| `target_evidence` | `confirmed_event` para 1, `verified_surveillance` para 0. |
| `event_at` | Data e hora do evento confirmado, com fuso. Vazio para 0. |

Solicitação de vistoria, vistoria realizada, atendimento, monitoramento e colocação ou reposição de lona devem manter tipos próprios na base de origem. Janelas de cobertura incerta devem ficar de fora do conjunto rotulado. A classe estática de um setor descreve sua condição mapeada.

## Variáveis

As colunas abaixo devem existir no snapshot. Células vazias representam ausência. No JSON, as mesmas variáveis são opcionais no objeto `features`. Informe valores comprovadamente disponíveis até `analysis_at`, incluindo o atraso de publicação ou de confirmação na origem.

| Campos | Unidade, origem e disponibilidade |
| --- | --- |
| `rain_observed_24h_mm`, `rain_observed_72h_mm`, `rain_observed_168h_mm` | mm, totais de intervalos horários de pluviógrafo ou grade validada com fim até o instante. Exigem cobertura integral de cada janela. Use somente medições publicadas até o instante. São indicadores de chuva antecedente. |
| `rain_forecast_horizon_mm` | mm, soma da previsão arquivada para a janela inteira, a partir do instante de análise. |
| `slope_deg` | Graus de 0 a 90, estatística setorial de modelo digital de elevação anterior ao instante. Registre resolução, método e edição. |
| `soil` | Classe de solo ou terreno, legenda e edição conhecidas no instante. |
| `previous_confirmed_events` | Contagem de eventos estritamente anteriores, confirmados até o instante, em período documentado com cobertura conhecida. |

Se informar chuva prevista, inclua `forecast_issued_at`, `forecast_available_at` e `forecast_valid_until` (CSV ou nível superior do JSON). Todos têm fuso. Emissão ≤ disponibilidade ≤ análise. O fim coincide com o instante de análise mais o horizonte. Conserve intervalos de início e fim e o instante de disponibilidade do boletim no arquivo de origem. Precipitação futura observada não entra nesse campo.

Antes de gerar o snapshot, preserve a proveniência das variáveis de terreno e das séries horárias, associe as fontes a setores conhecidos e selecione versões publicadas até a análise. `observed_rain` recebe as medições horárias já selecionadas por disponibilidade. A base atual não fornece horários nem metadados para essa preparação setorial.

## Manifesto do snapshot

Arquivo JSON com os seguintes campos.

| Campo | Valor |
| --- | --- |
| `snapshot_sha256` | SHA-256 em hexadecimal minúsculo, calculado sobre os bytes do CSV. |
| `source` | Referência da edição, origem e documentação auditável dos dados. Evite credenciais ou identificadores sigilosos. |
| `target_policy` | `confirmed_event_or_verified_surveillance_v1`. |
| `available_as_of_verified` | Booleano verdadeiro após conferir a disponibilidade histórica das entradas. |
| `demonstration` | Verdadeiro somente nos testes com dados sintéticos. Artefatos marcados assim ficam indisponíveis na API. |
| `validation_start`, `test_start` | ISO 8601 com fuso. Escolha as datas e fixe-as antes de avaliar o teste. |

## Avaliação e níveis

A preparação aprende imputação, escala e codificação no treino. O particionamento compara timestamps globais e expurga uma margem de 168 h mais o horizonte antes de cada corte. Episódios que cruzam partições ou a faixa expurgada são removidos por inteiro. Cada partição precisa das duas classes. O identificador de episódio deve refletir a duração e a extensão espacial das chuvas.

A avaliação compara prevalência constante, regressão logística e Random Forest por average precision na validação. O limiar binário maximiza F1 na validação. O teste é reservado para o modelo selecionado. Métricas incluem contagens de janelas positivas detectadas e perdidas, falsos positivos, precisão, recall, average precision, Brier e frequências observadas por faixa de score. A unidade das métricas é setor/instante/horizonte, de modo que um mesmo deslizamento pode aparecer em várias janelas.

Os quatro níveis são Normal, Atenção, Alerta e Crítico. Para habilitar a classificação, a revisão técnica deve definir três cortes usando a validação, com evidência de desempenho e custo de decisão. A configuração `artifacts/thresholds-24.json` exige `version`, `model_version`, `attention`, `alert` e `critical`. Os cortes devem ser estritamente crescentes entre 0 e 1. Cada corte é inclusivo no nível superior e a versão do modelo deve coincidir com o artefato. A avaliação binária fornece apenas um ponto de operação. Nenhum corte de risco foi definido para a base atual.

## Resposta da API

`GET /model/info` lista horizontes disponíveis, versões e métricas. `POST /predict` retorna setor, instante, horizonte, versão, score, nível, qualidade, justificativa e status de validação. `data_quality` descreve a completude das variáveis usadas pelo modelo (ou do contrato, quando sem modelo). A qualidade da medição depende da preparação na origem.

| Status | Resposta |
| --- | --- |
| `unavailable` | Sem modelo real avaliado para o horizonte ou sem nenhuma entrada utilizada. Score e nível nulos. |
| `not_calibrated` | Score experimental disponível, nível nulo por falta de limites versionados para o modelo. |
| `experimentally_evaluated` | Score e nível disponíveis, com a versão dos limites aplicados. |

