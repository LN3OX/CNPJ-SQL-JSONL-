import mysql.connector
import pandas as pd
import json
import os
import datetime
import time

# --- CONFIGURAÇÕES ---
config_banco = {
    'user': 'root',
    'password': '2000Silva.',  # <--- SUA SENHA AQUI
    'host': 'localhost',
    'database': 'dados_rfb',
    'port': 3306
}

ARQUIVO_SAIDA = 'rfb_completo_mongo.jsonl'
TAMANHO_LOTE = 50000  # Processa 50 mil empresas por vez

def carregar_sql(query, conn):
    return pd.read_sql(query, conn)

def converter_datas(obj):
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return str(obj)

def main():
    print("🔌 Conectando ao MySQL...")
    conn = mysql.connector.connect(**config_banco)
    
    # Vamos contar quantas empresas tem no total para mostrar progresso
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM empresa")
    total_empresas = cursor.fetchone()[0]
    cursor.close()
    
    print(f"📊 Total de empresas para processar: {total_empresas}")
    print(f"💾 Salvando em: {ARQUIVO_SAIDA}")

    offset = 0
    lote_numero = 1

    # Abre o arquivo para ir adicionando (append mode 'a')
    # Se quiser começar do zero, mude 'a' para 'w' na primeira vez
    modo_abertura = 'w' 
    
    start_global = time.time()

    while offset < total_empresas:
        inicio_lote = time.time()
        print(f"\n🔄 Processando Lote {lote_numero} (Empresas {offset} a {offset + TAMANHO_LOTE})...")

        try:
            # 1. Busca Empresas (LOTE ATUAL)
            query_empresa = f"SELECT * FROM empresa LIMIT {TAMANHO_LOTE} OFFSET {offset}"
            df_empresas = carregar_sql(query_empresa, conn)
            
            if df_empresas.empty:
                break

            # Pega os CNPJs desse lote para filtrar as outras tabelas
            lista_cnpjs = tuple(df_empresas['cnpj_basico'].tolist())
            
            # 2. Busca Dados Relacionados (Apenas para os CNPJs deste lote)
            # Usamos string formatting com join para evitar erro de sintaxe SQL se for apenas 1 CNPJ
            cnpjs_sql = ",".join([f"'{x}'" for x in lista_cnpjs])
            
            print(f"   ↳ Buscando Simples, Sócios e Estabelecimentos...")
            df_simples = carregar_sql(f"SELECT * FROM simples WHERE cnpj_basico IN ({cnpjs_sql})", conn)
            df_socios = carregar_sql(f"SELECT * FROM socios WHERE cnpj_basico IN ({cnpjs_sql})", conn)
            df_estab = carregar_sql(f"SELECT * FROM estabelecimento WHERE cnpj_basico IN ({cnpjs_sql})", conn)

            # 3. Processamento (Joins e Agrupamentos)
            print(f"   ↳ Agrupando dados...")
            
            # Agrupa Estabelecimentos
            df_estab_grouped = df_estab.groupby('cnpj_basico')[df_estab.columns.difference(['cnpj_basico'])].apply(
                lambda x: x.to_dict('records'), include_groups=False
            ).reset_index(name='lista_estabelecimentos')

            # Agrupa Sócios
            df_socios_grouped = df_socios.groupby('cnpj_basico')[df_socios.columns.difference(['cnpj_basico'])].apply(
                lambda x: x.to_dict('records'), include_groups=False
            ).reset_index(name='lista_socios')

            # Merge Tudo
            df_final = pd.merge(df_empresas, df_simples, on='cnpj_basico', how='left')
            df_final = pd.merge(df_final, df_estab_grouped, on='cnpj_basico', how='left')
            df_final = pd.merge(df_final, df_socios_grouped, on='cnpj_basico', how='left')

            # Limpeza de Listas Vazias
            for col in ['lista_estabelecimentos', 'lista_socios']:
                if col in df_final.columns:
                     df_final[col] = df_final[col].apply(lambda d: d if isinstance(d, list) else [])

            # 4. Escrever no Arquivo
            print(f"   ↳ Escrevendo no disco...")
            with open(ARQUIVO_SAIDA, modo_abertura, encoding='utf-8') as f:
                for _, row in df_final.iterrows():
                    documento = row.to_dict()
                    f.write(json.dumps(documento, default=converter_datas, ensure_ascii=False) + '\n')

            # Atualiza controle do loop
            modo_abertura = 'a' # Garante que os próximos lotes adicionem no fim do arquivo
            offset += TAMANHO_LOTE
            lote_numero += 1
            
            tempo_lote = time.time() - inicio_lote
            print(f"   ✅ Lote concluído em {tempo_lote:.2f} segundos.")

        except Exception as e:
            print(f"❌ Erro Crítico no lote {lote_numero}: {e}")
            break
            
    tempo_total = (time.time() - start_global) / 60
    print(f"\n🏁 Exportação FINALIZADA em {tempo_total:.2f} minutos!")
    conn.close()

if __name__ == "__main__":
    main()