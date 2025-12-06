import mysql.connector
import pandas as pd
import json
import os
import datetime

# --- 1. CONFIGURAÇÃO DO BANCO ---
config_banco = {
    'user': 'root',
    'password': '2000Silva.', # <--- RECOLOQUE SUA SENHA AQUI
    'host': 'localhost',
    'database': 'dados_rfb',
    'port': 3306
}

ARQUIVO_SAIDA = 'empresas_completa_mongo.jsonl'

def carregar_do_sql(query, conn):
    """Lê do MySQL e já retorna o DataFrame"""
    print(f"Executando: {query}...")
    return pd.read_sql(query, conn)

def converter_datas(obj):
    """Função auxiliar para converter datas em texto pro JSON"""
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return str(obj)

def main():
    print("🔌 Conectando ao MySQL...")
    try:
        conn = mysql.connector.connect(**config_banco)
    except Exception as e:
        print(f"❌ Erro de conexão: {e}")
        return

    try:
        # --- 2. CARREGAR DADOS DO SQL ---
        # ATENÇÃO: Mantive o LIMIT 1000 para o teste final.
        print("📥 Carregando tabelas (Amostra de 1000 registros)...")
        
        df_empresas = carregar_do_sql("SELECT * FROM empresa LIMIT 1000", conn)
        
        lista_cnpjs = tuple(df_empresas['cnpj_basico'].tolist())
        
        if not lista_cnpjs:
            print("Nenhuma empresa encontrada.")
            return

        # Carrega dados relacionados apenas a esses CNPJs
        query_socios = f"SELECT * FROM socios WHERE cnpj_basico IN {lista_cnpjs}"
        df_socios = carregar_do_sql(query_socios, conn)

        query_estab = f"SELECT * FROM estabelecimento WHERE cnpj_basico IN {lista_cnpjs}"
        df_estab = carregar_do_sql(query_estab, conn)

        # Tenta carregar CNAE (se a tabela existir)
        try:
            df_cnae = carregar_do_sql("SELECT codigo, nome as descricao FROM cnae", conn)
            cnae_lookup = df_cnae.set_index('codigo')['descricao'].to_dict()
        except:
            print("⚠️ Tabela CNAE não encontrada ou erro ao carregar. Seguindo sem descrições.")
            cnae_lookup = {}

        
        # --- 3. TRANSFORMAÇÃO (A MÁGICA DO COMPOSITE) ---
        print("🔨 Processando e agrupando dados...")

        # Agrupar Estabelecimentos (Correção do Warning: include_groups=False)
        df_estab_grouped = df_estab.groupby('cnpj_basico')[df_estab.columns.difference(['cnpj_basico'])].apply(
            lambda x: x.to_dict('records'), include_groups=False
        ).reset_index(name='lista_estabelecimentos')

        # Otimização: Adicionar a descrição do CNAE de forma vetorizada
        def enriquecer_cnae(lista_estabelecimentos, lookup):
            for estab in lista_estabelecimentos:
                cod_cnae = str(estab.get('cnae_fiscal_principal', ''))
                estab['descricao_cnae'] = lookup.get(cod_cnae, 'CÓDIGO NÃO ENCONTRADO')
            return lista_estabelecimentos

        # Agrupar Sócios
        df_socios_grouped = df_socios.groupby('cnpj_basico')[df_socios.columns.difference(['cnpj_basico'])].apply(
            lambda x: x.to_dict('records'), include_groups=False
        ).reset_index(name='lista_socios')

        # Juntar tudo na tabela principal
        df_final = pd.merge(df_empresas, df_estab_grouped, on='cnpj_basico', how='left')
        df_final = pd.merge(df_final, df_socios_grouped, on='cnpj_basico', how='left')

        # Preencher vazios com listas []
        for col in ['lista_estabelecimentos', 'lista_socios']:
            df_final[col] = df_final[col].apply(lambda d: d if isinstance(d, list) else [])

        # Otimização: Aplicar enriquecimento de CNAE de forma vetorizada
        df_final['lista_estabelecimentos'] = df_final['lista_estabelecimentos'].apply(
            lambda x: enriquecer_cnae(x, cnae_lookup)
        )

        
        # --- 4. EXPORTAÇÃO PARA JSON ---
        print(f"💾 Salvando em {ARQUIVO_SAIDA}...")
        
        # Otimização: Usar to_json com orient='records' para evitar iterrows()
        # O resultado é uma string JSON por linha, que é o formato JSONL desejado.
        # O 'date_format' é necessário para garantir que as datas sejam serializadas corretamente.
        # O 'lines=True' garante o formato JSONL.
        # O 'default=converter_datas' não é diretamente suportado pelo to_json,
        # mas como as datas já foram convertidas para string pelo 'date_format',
        # e o enriquecimento de CNAE foi feito, podemos usar o to_json.
        
        # NOTA: O pandas to_json não suporta o `default` para serialização de objetos complexos
        # como listas de dicionários. A abordagem mais segura para manter a saída idêntica
        # é converter o DataFrame para uma lista de dicionários e iterar sobre ela,
        # mas de forma mais eficiente que iterrows().
        
        # Otimização 2.0: Converter para lista de dicionários e usar json.dumps
        # Isso é muito mais rápido que iterrows() e permite o uso do default=converter_datas
        
        documentos = df_final.to_dict('records')
        
        with open(ARQUIVO_SAIDA, 'w', encoding='utf-8') as f:
            for documento in documentos:
                # O PULO DO GATO: default=converter_datas
                # Isso resolve o erro de data
                f.write(json.dumps(documento, default=converter_datas, ensure_ascii=False) + '\n')

        print(f"✅ SUCESSO! Arquivo '{ARQUIVO_SAIDA}' gerado na sua pasta.")

    except Exception as e:
        print(f"❌ Erro durante o processo: {e}")
        # Mostra onde foi o erro detalhado
        import traceback
        traceback.print_exc()
    finally:
        if 'conn' in locals() and conn.is_connected():
            conn.close()

if __name__ == "__main__":
    main()