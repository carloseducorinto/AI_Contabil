# tests/test_agents/test_xml_parser_agent.py
"""
Testes unitários para XmlParserAgent.
Testa parsing de XML, validações, extração de dados e tratamento de erros.
"""

import pytest
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock

from agents.xml_parser_agent import XmlParserAgent, XmlParsingError, XmlValidationError
from agents.base_agent import AgentValidationError, AgentProcessingError
from application.state import EstadoProcessamento, StatusProcessamento, TipoOperacao


class TestXmlParserAgent:
    """Testes principais para XmlParserAgent."""
    
    @pytest.fixture
    def xml_parser_agent(self):
        """Agente parser para testes."""
        return XmlParserAgent()
    
    @pytest.fixture
    def xml_nfe_valido(self):
        """XML de NFe válido para testes."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<NFe xmlns="http://www.portalfiscal.inf.br/nfe">
    <infNFe>
        <ide>
            <nNF>123456</nNF>
            <serie>1</serie>
            <dhEmi>2024-01-08T10:30:00</dhEmi>
            <tpNF>1</tpNF>
        </ide>
        <emit>
            <CNPJ>12345678000190</CNPJ>
            <enderEmit>
                <UF>SP</UF>
            </enderEmit>
        </emit>
        <dest>
            <CNPJ>98765432000123</CNPJ>
            <enderDest>
                <UF>RJ</UF>
            </enderDest>
        </dest>
        <det>
            <prod>
                <cProd>001</cProd>
                <xProd>Notebook Gamer</xProd>
                <NCM>84713012</NCM>
                <CFOP>5102</CFOP>
                <qCom>1.0000</qCom>
                <vUnCom>1500.00</vUnCom>
                <vProd>1500.00</vProd>
            </prod>
        </det>
    </infNFe>
</NFe>"""
    
    @pytest.fixture
    def estado_com_xml(self, xml_nfe_valido):
        """Estado com XML válido."""
        estado = EstadoProcessamento()
        estado.documento_xml_raw = xml_nfe_valido
        return estado
    
    def test_agent_initialization(self, xml_parser_agent):
        """Testa inicialização do agente."""
        assert xml_parser_agent.agent_name == "XmlParserAgent"
        assert xml_parser_agent.version == "1.0.0"
        assert xml_parser_agent._parsing_count == 0
        assert xml_parser_agent._successful_parsing_count == 0
        assert xml_parser_agent._failed_parsing_count == 0
    
    def test_validate_xml_inputs_success(self, xml_parser_agent, estado_com_xml):
        """Testa validação bem-sucedida dos inputs."""
        # Não deve levantar exceção
        xml_parser_agent._validate_xml_inputs(estado_com_xml)
    
    def test_validate_no_xml_content(self, xml_parser_agent):
        """Testa validação falhando sem XML."""
        estado = EstadoProcessamento()
        
        with pytest.raises(AgentValidationError) as exc_info:
            xml_parser_agent._validate_xml_inputs(estado)
        
        assert "documento_xml_raw é obrigatório" in str(exc_info.value)
    
    def test_validate_empty_xml(self, xml_parser_agent):
        """Testa validação falhando com XML vazio."""
        estado = EstadoProcessamento()
        estado.documento_xml_raw = "   "
        
        with pytest.raises(AgentValidationError) as exc_info:
            xml_parser_agent._validate_xml_inputs(estado)
        
        assert "XML não pode estar vazio" in str(exc_info.value)
    
    def test_validate_invalid_xml_format(self, xml_parser_agent):
        """Testa validação falhando com formato inválido."""
        estado = EstadoProcessamento()
        estado.documento_xml_raw = "not xml content"
        
        with pytest.raises(AgentValidationError) as exc_info:
            xml_parser_agent._validate_xml_inputs(estado)
        
        assert "não parece ser XML válido" in str(exc_info.value)
    
    def test_successful_xml_parsing(self, xml_parser_agent, estado_com_xml):
        """Testa parsing bem-sucedido de XML."""
        resultado = xml_parser_agent.execute(estado_com_xml)
        
        # Verifica se DocumentoFiscal foi criado
        assert resultado.documento_fiscal is not None
        
        # Verifica dados extraídos
        doc = resultado.documento_fiscal
        assert doc.numero_nfe == "123456"
        assert doc.serie == "1"
        assert doc.cnpj_emitente.valor == "12345678000190"
        assert doc.cnpj_destinatario.valor == "98765432000123"
        assert doc.uf_emitente == "SP"
        assert doc.uf_destinatario == "RJ"
        assert doc.tipo_operacao == TipoOperacao.SAIDA
        assert len(doc.itens) == 1
        
        # Verifica item extraído
        item = doc.itens[0]
        assert item.codigo_produto == "001"
        assert item.descricao == "Notebook Gamer"
        assert item.ncm == "84713012"
        assert item.cfop == "5102"
        assert item.quantidade == 1.0
        assert item.valor_unitario.valor == Decimal("1500.00")
        assert item.valor_total.valor == Decimal("1500.00")
        
        # Verifica hash foi calculado
        assert doc.hash_xml is not None
        assert len(doc.hash_xml) == 64  # SHA-256 hex
    
    def test_update_agent_metrics_success(self, xml_parser_agent, estado_com_xml):
        """Testa atualização de métricas em caso de sucesso."""
        xml_parser_agent.execute(estado_com_xml)
        
        assert xml_parser_agent._parsing_count == 1
        assert xml_parser_agent._successful_parsing_count == 1
        assert xml_parser_agent._failed_parsing_count == 0
        assert xml_parser_agent._total_items_extracted == 1
    
    def test_get_agent_specific_metrics(self, xml_parser_agent):
        """Testa obtenção de métricas específicas do agente."""
        # Simula algumas execuções
        xml_parser_agent._parsing_count = 10
        xml_parser_agent._successful_parsing_count = 8
        xml_parser_agent._failed_parsing_count = 2
        xml_parser_agent._total_items_extracted = 24
        
        metrics = xml_parser_agent.get_agent_specific_metrics()
        
        assert metrics["parsing_total"] == 10
        assert metrics["parsing_successful"] == 8
        assert metrics["parsing_failed"] == 2
        assert metrics["success_ratio_percent"] == 80.0
        assert metrics["total_items_extracted"] == 24
        assert metrics["avg_items_per_document"] == 3.0
        assert "agent_name" in metrics  # Verifica herança do BaseAgent
    
    def test_xml_malformado(self, xml_parser_agent):
        """Testa tratamento de XML malformado."""
        estado = EstadoProcessamento()
        estado.documento_xml_raw = "<NFe><infNFe><ide>malformed xml"
        
        # O BaseAgent envolve exceções específicas em AgentProcessingError
        with pytest.raises(AgentProcessingError) as exc_info:
            xml_parser_agent.execute(estado)
        
        assert "XML malformado" in str(exc_info.value)
        
        # Verifica métricas de falha
        assert xml_parser_agent._failed_parsing_count == 1