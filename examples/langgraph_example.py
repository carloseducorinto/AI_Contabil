import logging
from pathlib import Path
from application.workflow import process_nfe_langgraph

# Configurar logging
logging.basicConfig(level=logging.INFO)

def processar_xmls_em_pasta(pasta: str):
    """Lê todos os arquivos XML da pasta e processa via LangGraph."""
    pasta_xml = Path(pasta)
    arquivos_xml = list(pasta_xml.glob("*.xml"))

    if not arquivos_xml:
        print(f"⚠️ Nenhum arquivo XML encontrado em {pasta_xml.resolve()}")
        return

    for arquivo in arquivos_xml:
        print("\n" + "=" * 60)
        print(f"📄 Processando: {arquivo.name}")
        print("=" * 60)

        try:
            xml_content = arquivo.read_text(encoding="utf-8")
            resultado = process_nfe_langgraph(xml_content)

            print("✅ Pipeline executado com sucesso!")
            print(f"📄 Status: {resultado.status.value if hasattr(resultado.status, 'value') else resultado.status}")
            print(f"📋 CFOP: {resultado.classificacao_fiscal.cfop_aplicado}")
            print(f"🔢 NCM: {resultado.classificacao_fiscal.ncm_aplicado}")
            print(f"💰 Conta Débito: {resultado.contas_contabeis.conta_debito}")
            print(f"💰 Conta Crédito: {resultado.contas_contabeis.conta_credito}")
        except Exception as e:
            print(f"❌ Erro ao processar {arquivo.name}: {e}")

if __name__ == "__main__":
    print("🧮 Sistema de Agentes Contábeis - LangGraph")
    print("📂 Lendo XMLs da pasta: data/xml_nfe")
    processar_xmls_em_pasta("data/xml_nfe")
