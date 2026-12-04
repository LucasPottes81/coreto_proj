# Auditoria da base de Recife

A pasta `data/` continha um único arquivo de entrada, `tabela_de Dados_RMR.csv` (85.124 bytes). O CSV tem 55 colunas, separador vírgula, decimal ponto e codificação UTF-8 com BOM. Seu SHA-256 é `260d227b70935c83c0774734f39b80fd7933e3ecd9b7690e13c23a2af7c5d74d`. O comando de auditoria lê o original e grava arquivos separados em `data/auditoria/`.

A cobertura observada contém 15 municípios de Pernambuco: Abreu e Lima, Araçoiaba, Cabo de Santo Agostinho, Camaragibe, Goiana, Igarassu, Ilha de Itamaracá, Ipojuca, Itapissuma, Jaboatão dos Guararapes, Moreno, Olinda, Paulista, Recife e São Lourenço da Mata. Todos os registros retidos trazem simultaneamente `municipio=Recife` e `cd_municipio=2611606`. O arquivo não tem coluna de UF. Nenhum registro dependeu de centroides para confirmar o município. [Código oficial de Recife no IBGE](https://www.ibge.gov.br/cidades-e-estados/pe/recife.html)

| Resultado | Registros |
| --- | ---: |
| Entrada | 327 |
| Recife | 95 |
| Excluídos por pertencerem a outro município | 232 |
| Duplicados exatos no CSV de entrada | 0 |
| Localização indeterminada | 0 |
| Linhas com pelo menos uma célula vazia, entrada | 327 |
| Linhas com pelo menos uma célula vazia, Recife | 95 |

Em Recife há 95 nomes de bairro distintos, 94 marcados como `bairro_ibge=True`. A cobertura SGB está sinalizada como falsa para os 95, e os 10 campos temáticos SGB estão vazios para todos. A cobertura de Defesa Civil está sinalizada como verdadeira em 94. Dez linhas não têm solo próximo estimado nem distância correspondente. A auditoria considera células em branco como ausentes e preserva os zeros presentes. [Contagens por coluna](auditoria-recife.json)

O comando gera `recife.csv`, `excluidos.csv` com motivos, `localizacao_indeterminada.csv` e `relatorio.json`. Para dados com apenas coordenadas, forneça a malha municipal oficial do IBGE em `--ibge-boundary` e indique a coluna de código municipal em `--boundary-code-column` se diferir de `CD_MUN`. Prepare os pontos em longitude/latitude WGS84 antes da auditoria. O filtro inclui pontos na fronteira e exige uma geometria válida com CRS declarado. [Malha Municipal do IBGE](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas-territoriais.html)

## Mapeamento do esquema observado

| Colunas originais | Significado e unidade inferíveis do cabeçalho |
| --- | --- |
| `municipio`, `cd_municipio`, `bairro`, `bairro_ibge` | Nome e código municipal, nome do bairro e indicador de classificação IBGE na base. |
| `lat_centroide`, `lon_centroide` | Coordenadas do centroide em graus aparentes. CRS original não informado. |
| `n_setores_censitarios`, `n_setores_fcu`, `area_km2`, `pct_area_fcu`, `pct_area_rural` | Contagens, área em km² e percentuais. O CSV não contém identificadores ou polígonos dos setores. |
| `solo_dominante`, `pct_area_argissolo`, `pct_area_sem_classe_solo`, `solo_proximo_estimado`, `dist_solo_proximo_km` | Classe dominante, percentuais, classe estimada nas proximidades e distância em km. Há menção ao ZAPE em valores de solo, sem edição declarada. |
| `chuva_estacao_principal`, `chuva_dist_estacao_km` | Identificador textual da estação principal e distância em km. |
| `chuva_total_2024_mm`, `chuva_max_24h_mm`, `chuva_max_72h_mm`, `chuva_dias_ge_50mm`, `chuva_dias_ge_100mm`, `chuva_dias_com_dado` | Total de 2024, máximos agregados em mm e dias associados a limiares ou cobertura. O ano de 2024 está explícito no total. Há valores fracionários em campos de dias, sem método de agregação documentado. |
| `sgb_setores_risco`, `sgb_muito_alto`, `sgb_alto`, `sgb_medio`, `sgb_pessoas_risco`, `sgb_domicilios_risco`, `sgb_edificacoes_risco`, `sgb_deslizamentos`, `sgb_inundacoes`, `sgb_processo_predominante`, `cobertura_sgb` | Contagens e classificação de mapeamento, processo predominante e flag de cobertura. A edição do mapeamento não está declarada. |
| `dc_registros_total`, `dc_registros_sem_duplicados`, `dc_monitoramento`, `dc_vistorias`, `dc_lonas_colocacao`, `dc_lonas_reposicao`, `dc_lonas_area_m2` | Contagens agregadas de registros, monitoramentos, vistorias e intervenções com lona, além da área em m². A contagem de registros sem duplicatas é um campo da fonte. |
| `dc_risco_R1`, `dc_risco_R2`, `dc_risco_R3`, `dc_risco_R4`, `dc_pct_risco_R3_R4` | Contagens por classe de risco e percentual de R3/R4. |
| `dc_oc_deslizamentos_barreiras`, `dc_oc_imoveis_danos_risco`, `dc_oc_alagamentos`, `dc_oc_desabamentos`, `dc_oc_vitimas` | Contagens agregadas por tipo, sem identificador, horário ou evidência individual de confirmação do evento. |
| `dc_ranking`, `dc_mes_pico`, `cobertura_defesa_civil` | Ranking, mês de pico sem ano explícito e flag de cobertura agregada. |

## Viabilidade do modelo

O desfecho observável é a contagem agregada declarada por bairro. O CSV não permite distinguir temporalmente pedido de vistoria, atendimento, instalação de lona e evento confirmado. O mês de pico, os máximos históricos e as classes R1–R4 não identificam uma janela de previsão. Não há estimativa real de desempenho ou risco para publicar.

Para treinar são necessários um cadastro geográfico com identificadores estáveis de setor, registros individuais com horário de ocorrência e de confirmação, evidência de vigilância para as janelas negativas, blocos de episódios de chuva, variáveis de terreno datadas e séries observadas com horários de medição e disponibilidade. Para avaliar um modelo que use previsão meteorológica, são necessários boletins históricos com horário de emissão, disponibilidade e intervalos previstos. As fontes, edições, unidades e métodos de agregação devem acompanhar o snapshot.

