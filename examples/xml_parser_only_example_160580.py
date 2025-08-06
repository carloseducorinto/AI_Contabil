# examples/xml_parser_only_example.py
"""
Exemplo demonstrando apenas o XmlParserAgent funcionando.
Este exemplo não falha porque não tenta usar o ClassificadorContabilAgent.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from agents.xml_parser_agent import XmlParserAgent
from application.state import EstadoProcessamento

# Configurar logging
logging.basicConfig(level=logging.INFO)

def exemplo_xml_parser_isolado():
    """Demonstra o XmlParserAgent funcionando isoladamente."""
    
    xml_nfe = """<?xml version="1.0" encoding="UTF-8"?>
    <nfeProc xmlns="http://www.portalfiscal.inf.br/nfe">
        <NFe>
            <infNFe Id="NFe35240614200166000187550010000000001000000001">
                <ide>
                    <cUF>35</cUF>
                    <cNF>00000001</cNF>
                    <natOp>Venda de mercadoria</natOp>
                    <mod>55</mod>
                    <serie>001</serie>
                    <nNF>000000001</nNF>
                    <dhEmi>2024-01-15T10:30:00-03:00</dhEmi>
                    <tpNF>1</tpNF>
                </ide>
                <emit>
                    <CNPJ>14200166000187</CNPJ>
                    <xNome>EMPRESA TESTE LTDA</xNome>
                    <enderEmit>
                        <xLgr>RUA TESTE</xLgr>
                        <nro>123</nro>
                        <xBairro>CENTRO</xBairro>
                        <cMun>3550308</cMun>
                        <xMun>SAO PAULO</xMun>
                        <UF>SP</UF>
                        <CEP>01234567</CEP>
                    </enderEmit>
                    <IE>123456789</IE>
                </emit>
                <dest>
                    <CNPJ>12345678000123</CNPJ>
                    <xNome>CLIENTE TESTE</xNome>
                    <enderDest>
                        <xLgr>RUA CLIENTE</xLgr>
                        <nro>456</nro>
                        <xBairro>VILA TESTE</xBairro>
                        <cMun>3550308</cMun>
                        <xMun>SAO PAULO</xMun>
                        <UF>SP</UF>
                        <CEP>09876543</CEP>
                    </enderDest>
                    <IE>987654321</IE>
                </dest>
                <det nItem="1">
                    <prod>
                        <cProd>PROD001</cProd>
                        <cEAN/>
                        <xProd>PRODUTO TESTE</xProd>
                        <NCM>12345678</NCM>
                        <CFOP>5102</CFOP>
                        <uCom>UN</uCom>
                        <qCom>1.0000</qCom>
                        <vUnCom>100.0000</vUnCom>
                        <vProd>100.00</vProd>
                        <cEANTrib/>
                        <uTrib>UN</uTrib>
                        <qTrib>1.0000</qTrib>
                        <vUnTrib>100.0000</vUnTrib>
                    </prod>
                </det>
            </infNFe>
        </NFe>
    </nfeProc>"""
    
    print("🧪 Exemplo XmlParserAgent Isolado")
    print("="*40)
    
    try:
        # Criar estado inicial
        estado = EstadoProcessamento()
        estado.documento_xml_raw = xml_nfe
        
        # Executar apenas o XML Parser
        xml_parser = XmlParserAgent()
        resultado = xml_parser.execute(estado)
        
        print("✅ XmlParserAgent executado com sucesso!")
        print(f"📄 Documento fiscal criado: {resultado.documento_fiscal is not None}")
        
        if resultado.documento_fiscal:
            doc = resultado.documento_fiscal
            print(f"🏢 CNPJ Emitente: {doc.cnpj_emitente.valor}")
            print(f"👤 CNPJ Destinatário: {doc.cnpj_destinatario.valor}")
            print(f"🌍 Operação: {doc.uf_emitente} → {doc.uf_destinatario}")
            print(f"📦 Itens: {len(doc.itens)}")
            print(f"💰 Valor total: R$ {doc.valor_total.valor}")
            
            for i, item in enumerate(doc.itens, 1):
                print(f"   Item {i}: {item.descricao} - CFOP: {item.cfop}, NCM: {item.ncm}")
        
        print("\n🎯 Demonstração: XmlParserAgent ✅ + BaseAgent ✅ + Logging ✅")
        
    except Exception as e:
        print(f"❌ Erro: {e}")
        
if __name__ == "__main__":
    exemplo_xml_parser_isolado()