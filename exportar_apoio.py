import mysql.connector
import pandas as pd
import os

# --- CONFIGURAÇÃO ---
config_banco = {
    'user': 'root',
    'password': '2000Silva.', # <--- SUA SENHA AQUI
    'host': 'localhost',
    'database': 'dados_rfb',
    'port': 3306
}

# Tabelas pequenas que cabem na memória
tabelas_apoio = ['munic', 'natju', 'pais', 'quals', 'cnae']

def main():
    print("🔌 Conectando para exportar tabelas de apoio...")
    conn = mysql.connector.connect(**config_banco)

    for tabela in tabelas_apoio:
        try:
            print(f"📦 Exportando '{tabela}'...", end="")
            df = pd.read_sql(f"SELECT * FROM {tabela}", conn)
            
            nome_arquivo = f"referencia_{tabela}.json"
            df.to_json(nome_arquivo, orient='records', force_ascii=False, indent=4)
            print(f" ✅ ({len(df)} registros)")
            
        except Exception as e:
            print(f" ❌ Erro: {e}")

    conn.close()
    print("🏁 Tabelas de apoio finalizadas!")

if __name__ == "__main__":
    main()