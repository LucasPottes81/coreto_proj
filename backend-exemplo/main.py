# Exemplo mínimo de backend. Rode com:
#   pip install fastapi uvicorn
#   uvicorn main:app --reload --port 8000
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# CORS: libera o front (local e Vercel) para chamar este servidor.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://SEU-PROJETO.vercel.app"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/setores")
def setores():
    # Troque pelos resultados reais do modelo de machine learning.
    return [
        {
            "id": "alto-jose-do-pinho",            # precisa bater com o id do mapa no front
            "nome": "Alto José do Pinho",
            "saturacao": {"h24": 52, "h48": 66, "h72": 78},  # % de saturação do solo
            "vulnerabilidade": 1.2,                 # 0.5 (baixa) a 1.5 (alta)
            "declividade": "Alta (acima de 30%)",
            "solo": "Argissolo",
            "vistorias": 14,
        },
        # ... demais setores
    ]
