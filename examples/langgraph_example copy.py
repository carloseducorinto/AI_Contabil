# examples/langgraph_example.py
"""
Exemplo de uso do LangGraph Pipeline para processamento de NFe.
Demonstra como usar o sistema de agentes contábeis com grafo direcionado.
"""

import logging
from application.workflow import LangGraphContabilPipeline, process_nfe_langgraph

# Configurar logging para ver o que está acontecendo
logging.basicConfig(level=logging.INFO)

def exemplo_basico():
    """Exemplo básico de processamento de NFe com LangGraph."""
    
    # XML de exemplo (simplificado para demonstração)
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
                    <idDest>2</idDest>
                    <cMunFG>3550308</cMunFG>
                    <tpImp>1</tpImp>
                    <tpEmis>1</tpEmis>
                    <cDV>1</cDV>
                    <tpAmb>2</tpAmb>
                    <finNFe>1</finNFe>
                    <indFinal>1</indFinal>
                    <indPres>1</indPres>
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
    
    print("🚀 Iniciando processamento com LangGraph...")
    print("="*50)
    
    try:
        # Executa o pipeline completo: XML Parser → DadosParceiro → ClassificadorContabil
        resultado = process_nfe_langgraph(xml_nfe)
        
        print("✅ Pipeline executado com sucesso!")
        print(f"📄 Status: {resultado.status.value if hasattr(resultado.status, 'value') else resultado.status}")
        print(f"🔍 Document fiscal extraído: {resultado.documento_fiscal is not None}")
        print(f"📊 Classificação aplicada: {resultado.classificacao_fiscal is not None}")
        print(f"👥 Agentes executados: {resultado.historico_agentes}")
        
        # === DETALHES DA CLASSIFICAÇÃO CONTÁBIL ===
        if resultado.classificacao_fiscal:
            print("\n🏷️ === RESULTADO DA CLASSIFICAÇÃO CONTÁBIL ===")
            print(f"📋 CFOP Aplicado: {resultado.classificacao_fiscal.cfop_aplicado}")
            print(f"🔢 NCM Aplicado: {resultado.classificacao_fiscal.ncm_aplicado}")
            print(f"🌍 UF Origem: {resultado.classificacao_fiscal.uf_origem}")
            print(f"🎯 UF Destino: {resultado.classificacao_fiscal.uf_destino}")
            print(f"📊 Regime Tributário: {resultado.classificacao_fiscal.regime_tributario_aplicado.value}")
            print(f"🔄 Tipo Operação: {resultado.classificacao_fiscal.tipo_operacao_classificada.value}")
            print(f"📝 Observações: {resultado.classificacao_fiscal.observacoes_fiscais or 'N/A'}")
            print(f"📜 Regras Aplicadas: {', '.join(resultado.classificacao_fiscal.regras_aplicadas)}")
            print(f"📁 Fonte de Dados: {resultado.classificacao_fiscal.fonte_dados}")
            
            # Contas contábeis aplicadas
            if resultado.contas_contabeis:
                print(f"\n💰 Contas Contábeis:")
                print(f"  📤 Conta Débito: {resultado.contas_contabeis.conta_debito}")
                print(f"  📥 Conta Crédito: {resultado.contas_contabeis.conta_credito}")
            
            # Detalhes dos itens classificados
            if resultado.documento_fiscal and resultado.documento_fiscal.itens:
                print(f"\n📦 Itens Processados ({len(resultado.documento_fiscal.itens)}):")
                for i, item in enumerate(resultado.documento_fiscal.itens, 1):
                    print(f"  {i}. {item.descricao}")
                    print(f"     NCM: {item.ncm} | CFOP: {item.cfop}")
                    print(f"     Qtd: {item.quantidade} | Valor Unit: R$ {item.valor_unitario.valor:.2f}")
                    print(f"     Valor Total: R$ {item.valor_total.valor:.2f}")
            
            # Dados do parceiro usado na classificação
            if resultado.dados_parceiro:
                print(f"\n👤 Dados do Parceiro Comercial:")
                print(f"  🏢 Razão Social: {resultado.dados_parceiro.razao_social}")
                print(f"  📄 CNPJ: {resultado.dados_parceiro.cnpj.valor}")
                print(f"  📊 Regime Tributário: {resultado.dados_parceiro.regime_tributario.value}")
                print(f"  🏷️ Tipo Parceiro: {resultado.dados_parceiro.tipo_parceiro.value}")
                print(f"  🌎 UF: {resultado.dados_parceiro.uf_estabelecimento}")
            
            print("=" * 50)
            
    except Exception as e:
        print(f"❌ Erro no pipeline: {e}")
        print("ℹ️  Verifique se os dados de entrada estão corretos")
        print("🔍 Pipeline: XmlParserAgent → DadosParceiroAgent → ClassificadorContabilAgent")
        

def exemplo_avancado():
    """Exemplo avançado com pipeline customizado e observabilidade."""
    
    print("\n🔧 Exemplo avançado com pipeline customizado...")
    print("="*50)
    
    # Cria pipeline customizado
    pipeline = LangGraphContabilPipeline()
    
    # Mostra visualização do grafo (se disponível)
    print("📊 Visualização do grafo:")
    print("="*50)
    visualizacao = pipeline.get_graph_visualization()
    print(visualizacao)
    print("="*50)
    
    # XML de exemplo
    xml_nfe = """<?xml version="1.0" encoding="UTF-8"?>
    <nfeProc xmlns="http://www.portalfiscal.inf.br/nfe">
        <NFe>
            <infNFe Id="NFe35240614200166000187550010000000002000000002">
                <ide>
                    <cUF>35</cUF>
                    <serie>001</serie>
                    <nNF>000000002</nNF>
                    <dhEmi>2024-01-15T11:00:00-03:00</dhEmi>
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
                        <cProd>PROD002</cProd>
                        <cEAN/>
                        <xProd>PRODUTO TESTE 2</xProd>
                        <NCM>87654321</NCM>
                        <CFOP>6102</CFOP>
                        <uCom>UN</uCom>
                        <qCom>2.0000</qCom>
                        <vUnCom>50.0000</vUnCom>
                        <vProd>100.00</vProd>
                        <cEANTrib/>
                        <uTrib>UN</uTrib>
                        <qTrib>2.0000</qTrib>
                        <vUnTrib>50.0000</vUnTrib>
                    </prod>
                </det>
            </infNFe>
        </NFe>
    </nfeProc>"""
    
    try:
        # Executa com thread_id específico - demonstra checkpointing
        thread_id = "exemplo_avancado_001"
        resultado = pipeline.process_nfe(xml_nfe, thread_id)
        
        print("✅ Pipeline avançado executado!")
        print(f"🆔 Thread ID: {thread_id}")
        print(f"📄 Status: {resultado.status.value if hasattr(resultado.status, 'value') else resultado.status}")
        print(f"⏱️  Tempo total: {resultado.metadados_processamento.timestamp_fim - resultado.metadados_processamento.timestamp_inicio}")
        
        # === DETALHES COMPLETOS DA CLASSIFICAÇÃO ===
        if resultado.classificacao_fiscal:
            print("\n🎯 === CLASSIFICAÇÃO CONTÁBIL DETALHADA ===")
            classificacao = resultado.classificacao_fiscal
            print(f"📋 CFOP Aplicado: {classificacao.cfop_aplicado}")
            print(f"🔢 NCM Aplicado: {classificacao.ncm_aplicado}")
            print(f"🌍 UF Origem: {classificacao.uf_origem}")
            print(f"🎯 UF Destino: {classificacao.uf_destino}")
            print(f"📊 Regime Tributário: {classificacao.regime_tributario_aplicado.value}")
            print(f"🔄 Tipo Operação: {classificacao.tipo_operacao_classificada.value}")
            print(f"📝 Observações Fiscais: {classificacao.observacoes_fiscais or 'N/A'}")
            print(f"📜 Regras Aplicadas: {', '.join(classificacao.regras_aplicadas)}")
            print(f"📁 Fonte de Dados: {classificacao.fonte_dados}")
            
            # Contas contábeis determinadas
            if resultado.contas_contabeis:
                print(f"\n💳 Plano de Contas:")
                print(f"  📤 Débito: {resultado.contas_contabeis.conta_debito}")
                print(f"  📥 Crédito: {resultado.contas_contabeis.conta_credito}")
            
            # Informações sobre o documento processado
            if resultado.documento_fiscal:
                doc = resultado.documento_fiscal
                print(f"\n📄 Documento Fiscal:")
                print(f"  🆔 Número NFe: {doc.numero_nfe}")
                print(f"  📅 Data Emissão: {doc.data_emissao}")
                print(f"  🔄 Tipo Operação: {doc.tipo_operacao.value}")
                print(f"  🏢 Emitente: {doc.cnpj_emitente.valor}")
                print(f"  👤 Destinatário: {doc.cnpj_destinatario.valor}")
                
                # Detalhamento dos itens
                if doc.itens:
                    print(f"\n📦 Análise dos Itens ({len(doc.itens)}):")
                    valor_total_nota = sum(item.valor_total.valor for item in doc.itens)
                    for i, item in enumerate(doc.itens, 1):
                        print(f"  📌 Item {i}: {item.descricao}")
                        print(f"     🏷️  NCM: {item.ncm} | CFOP: {item.cfop}")
                        print(f"     📊 Qtd: {item.quantidade} x R$ {item.valor_unitario.valor:.2f}")
                        print(f"     💵 Total: R$ {item.valor_total.valor:.2f}")
                    print(f"  💰 Valor Total da Nota: R$ {valor_total_nota:.2f}")
            
            # Detalhes do parceiro comercial
            if resultado.dados_parceiro:
                parceiro = resultado.dados_parceiro
                print(f"\n👥 Parceiro Comercial:")
                print(f"  🏢 Empresa: {parceiro.razao_social}")
                print(f"  📄 CNPJ: {parceiro.cnpj.valor}")
                print(f"  📊 Regime: {parceiro.regime_tributario.value}")
                print(f"  🏷️  Tipo: {parceiro.tipo_parceiro.value}")
                print(f"  🌍 UF: {parceiro.uf_estabelecimento}")
                print(f"  ✅ Contribuinte ICMS: {'Sim' if parceiro.contribuinte_icms else 'Não'}")
                if hasattr(parceiro, 'cnae_principal'):
                    print(f"  🏭 CNAE: {parceiro.cnae_principal}")
            
            print("=" * 60)
        
    except Exception as e:
        print(f"❌ Erro no pipeline avançado: {e}")
        print("ℹ️  Verifique logs acima para detalhes do erro")
        print("🔧 Pipeline executado: XML Parser → DadosParceiro → ClassificadorContabil")


if __name__ == "__main__":
    print("🧮 Sistema de Agentes Contábeis - LangGraph")
    print("Demonstração de processamento de NFe com grafo direcionado")
    print("="*60)
    
    # Executa exemplos
    exemplo_basico()
    exemplo_avancado()
    
    print("\n✅ Demonstração concluída!")