"""
Testes para EstadoProcessamento e Factory.
"""

import pytest
from datetime import datetime
import json

from application.state import (
    EstadoProcessamento, EstadoProcessamentoFactory,
    StatusProcessamento
)


class TestEstadoProcessamento:
    """Testes para EstadoProcessamento"""
    
    def test_estado_inicial(self):
        """Teste criação de estado inicial"""
        estado = EstadoProcessamento()
        
        assert estado.status == StatusProcessamento.PENDENTE
        assert estado.documento_xml_raw is None
        assert estado.documento_fiscal is None
        assert len(estado.historico_agentes) == 0
        assert estado.id_processamento is not None
    
    def test_estado_completo(self, estado_processamento_exemplo):
        """Teste estado com todos os campos preenchidos"""
        estado = estado_processamento_exemplo
        
        assert estado.documento_fiscal is not None
        assert estado.dados_parceiro is not None
        assert estado.classificacao_fiscal is not None
        assert estado.contas_contabeis is not None
        assert estado.metricas_qualidade is not None
    
    def test_marcar_processamento_concluido(self, estado_processamento_exemplo):
        """Teste marcação de processamento concluído"""
        estado = estado_processamento_exemplo
        
        # Marca como concluído
        estado.marcar_processamento_concluido()
        
        assert estado.status == StatusProcessamento.CONCLUIDO
        assert estado.metadados_processamento.timestamp_fim is not None
        assert estado.metadados_processamento.tempo_processamento_ms is not None
        assert estado.metadados_processamento.tempo_processamento_ms >= 0
    
    def test_adicionar_agente_historico(self, estado_processamento_exemplo):
        """Teste adição de agente ao histórico"""
        estado = estado_processamento_exemplo
        
        # Adiciona agentes
        estado.adicionar_agente_ao_historico("ClassificadorContabilAgent")
        estado.adicionar_agente_ao_historico("RetencaoTributariaAgent")
        
        assert len(estado.historico_agentes) == 2
        assert "ClassificadorContabilAgent:" in estado.historico_agentes[0]
        assert "RetencaoTributariaAgent:" in estado.historico_agentes[1]
    
    def test_serializacao_json(self, estado_processamento_exemplo):
        """Teste serialização para JSON"""
        estado = estado_processamento_exemplo
        
        # Serializa para JSON
        json_data = estado.model_dump_json()
        
        # Verifica se é JSON válido
        parsed = json.loads(json_data)
        assert parsed["status"] == "pendente"
        assert "id_processamento" in parsed
        assert "metadados_processamento" in parsed
    
    def test_validacao_assignment(self, estado_processamento_exemplo):
        """Teste validate_assignment=True"""
        estado = estado_processamento_exemplo
        
        # Altera status para valor válido
        estado.status = StatusProcessamento.CONCLUIDO
        assert estado.status == StatusProcessamento.CONCLUIDO
        
        # Tenta alterar para valor inválido
        with pytest.raises(ValueError):
            estado.status = "status_invalido"


class TestEstadoProcessamentoFactory:
    """Testes para EstadoProcessamentoFactory"""
    
    def test_criar_para_nfe(self):
        """Teste criação de estado para NFe"""
        xml_exemplo = "<NFe><infNFe>...</infNFe></NFe>"
        
        estado = EstadoProcessamentoFactory.criar_para_nfe(xml_exemplo)
        
        assert estado.documento_xml_raw == xml_exemplo
        assert estado.status == StatusProcessamento.PENDENTE
        assert estado.id_processamento is not None
        assert estado.metadados_processamento.timestamp_inicio is not None
    
    def test_criar_para_nfe_com_cnpj(self):
        """Teste criação com CNPJ específico"""
        xml_exemplo = "<NFe>...</NFe>"
        cnpj_parceiro = "12345678000190"
        
        estado = EstadoProcessamentoFactory.criar_para_nfe(
            xml_exemplo, cnpj_parceiro
        )
        
        assert estado.documento_xml_raw == xml_exemplo
        # CNPJ não é usado ainda, mas método não deve dar erro