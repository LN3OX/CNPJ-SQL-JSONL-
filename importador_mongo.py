import pymongo
import json
import os
import time

# --- CONFIGURAÇÕES ---
# String de conexão padrão do MongoDB local (visto no seu Compass)
MONGO_URI = "mongodb://localhost:27017/"

# Nome do Banco de Dados que será criado no MongoDB
DB_NAME = "DadosRFB"

# Tamanho do lote para inserção (5.000 é um bom equilíbrio para performance)
BATCH_SIZE = 5000

# Lista dos seus arquivos .JSONL e o nome da coleção de destino para cada um
# Baseado na sua imagem image_1.png
ARQUIVOS_PARA_IMPORTAR = [
    {"arquivo": "empresas_completa_mongo.JSONL", "colecao": "empresas_completa"},
    {"arquivo": "rfb_completo_mongo.JSONL", "colecao": "rfb_completo_principal"},
    # Adicione os outros arquivos de referência se quiser importar também. 
    # Se eles forem .JSON (arrays) e não .JSONL, a lógica de leitura muda um pouco.
    # Exemplo para .JSONL: {"arquivo": "outro_arquivo.JSONL", "colecao": "outra_colecao"},
]

# --- FUNÇÃO DE IMPORTAÇÃO ---
def importar_jsonl_para_mongo(filepath, db_name, collection_name):
    print(f"\n--- Iniciando importação de: {filepath} ---")
    
    if not os.path.exists(filepath):
        print(f"ERRO: Arquivo '{filepath}' não encontrado.")
        return

    # Conecta ao MongoDB
    client = pymongo.MongoClient(MONGO_URI)
    db = client[db_name]
    collection = db[collection_name]

    # Zera a coleção antes de começar (opcional, comente se não quiser)
    # collection.drop() 
    print(f"Conectado ao banco '{db_name}', coleção '{collection_name}'.")

    start_time = time.time()
    batch = []
    total_inserido = 0
    count_linhas = 0

    try:
        # Abre o arquivo .JSONL para leitura linha a linha
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                count_linhas += 1
                try:
                    # Converte a linha (string JSON) em um dicionário Python
                    doc = json.loads(line)
                    batch.append(doc)
                except json.JSONDecodeError as e:
                    print(f"Erro ao decodificar JSON na linha {count_linhas}: {e}")
                    continue

                # Quando o lote atinge o tamanho definido, insere no banco
                if len(batch) >= BATCH_SIZE:
                    collection.insert_many(batch)
                    total_inserido += len(batch)
                    print(f"Processado: {total_inserido} documentos...")
                    batch = [] # Limpa o lote

            # Insere o restante dos documentos que sobraram no último lote
            if batch:
                collection.insert_many(batch)
                total_inserido += len(batch)
                
        end_time = time.time()
        print(f"\n>>> Sucesso! Arquivo '{filepath}' importado.")
        print(f"Total de documentos inseridos: {total_inserido}")
        print(f"Tempo total: {(end_time - start_time) / 60:.2f} minutos.")

    except Exception as e:
        print(f"Ocorreu um erro crítico durante a importação: {e}")
    finally:
        client.close()

# --- EXECUÇÃO PRINCIPAL ---
if __name__ == "__main__":
    print("Iniciando processo de carga no MongoDB...")
    
    for item in ARQUIVOS_PARA_IMPORTAR:
        importar_jsonl_para_mongo(item["arquivo"], DB_NAME, item["colecao"])
    
    print("\n--- Processo de carga finalizado! Verifique seu MongoDB Compass. ---")