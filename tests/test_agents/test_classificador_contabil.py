# tests/test_agents/test_classificador_contabil.py
"""
Testes unitários para ClassificadorContabilAgent.
Testa algoritmos de classificação, fallbacks, scoring e integração com bases de dados.
"""

import pytest
import pandas as pd
from decimal import Decimal
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from pydantic_core import ValidationError

from agents.classificador_contabil import (
    ClassificadorContabilAgent, ClassificationEngine, ClassificationResult
)
from agents.base_agent import AgentValidationError
from services.data_loaders import DataLoader
from application.state import (
    EstadoProcessamento, DocumentoFiscal, DadosParceiro, ItemDocumentoFiscal,
    CNPJ, Dinheiro, TipoOperacao, RegimeTributario, TipoParceiro,
    StatusProcessamento, ClassificacaoFiscal, ContasContabeis, MetricasQualidade
)


class TestClassificationResult:
    """Testes para ClassificationResult."""
    
    def test_classification_result_creation(self):
        """Testa criação de resultado de classificação."""
        result = ClassificationResult(
            cfop="5102",
            ncm="84713012",
            conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001",
            uf_origem="SP",
            uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.95,
            score_mapeamento=0.92,
            regras_aplicadas=["MATCH_EXACT"],
            observacoes="Teste"
        )
        
        assert result.cfop == "5102"
        assert result.ncm == "84713012"
        assert result.score_confianca == 0.95
        assert result.regras_aplicadas == ["MATCH_EXACT"]
        assert result.regime_tributario == RegimeTributario.LUCRO_REAL


class TestClassificationEngine:
    """Testes para ClassificationEngine."""
    
    @pytest.fixture
    def mock_data_loader(self):
        """Mock do DataLoader para testes."""
        mock_loader = Mock(spec=DataLoader)
        
        # Dados de exemplo para o mapeamento CFOP/NCM
        mock_df = pd.DataFrame({
            'cfop': ['5102', '6102', '5933'],
            'ncm_prefix': ['8471', '8471', ''],
            'uf_origem': ['SP', 'SP', 'SP'],
            'uf_destino': ['RJ', 'AM', 'RJ'],
            'regime_tributario': ['Lucro Real', 'Lucro Real', 'Lucro Real'],
            'conta_debito': ['1.1.02.01.001', '1.1.02.01.003', '1.1.02.02.001'],
            'conta_credito': ['4.1.01.01.001', '4.1.01.02.003', '4.1.02.01.001'],
            'observacoes': ['Equipamentos', 'Zona Franca', 'Serviços']
        })
        
        mock_loader.load_cfop_ncm_mapping.return_value = mock_df
        return mock_loader
    
    @pytest.fixture
    def classification_engine(self, mock_data_loader):
        """Engine de classificação para testes."""
        return ClassificationEngine(mock_data_loader)
    
    @pytest.fixture
    def documento_exemplo(self):
        """Documento fiscal de exemplo."""
        item = ItemDocumentoFiscal(
            descricao="Notebook",
            ncm="84713012",
            cfop="5102",
            quantidade=1.0,
            valor_unitario=Dinheiro(valor=Decimal("1500.00")),
            valor_total=Dinheiro(valor=Decimal("1500.00"))
        )
        
        return DocumentoFiscal(
            numero_nfe="123456",
            serie="1",
            cnpj_emitente=CNPJ(valor="12345678000190"),
            cnpj_destinatario=CNPJ(valor="98765432000123"),
            data_emissao=datetime.now(),
            valor_total=Dinheiro(valor=Decimal("1500.00")),
            tipo_operacao=TipoOperacao.SAIDA,
            uf_emitente="SP",
            uf_destinatario="RJ",
            itens=[item],
            hash_xml="test_hash"
        )
    
    @pytest.fixture
    def parceiro_exemplo(self):
        """Parceiro de exemplo."""
        return DadosParceiro(
            cnpj=CNPJ(valor="98765432000123"),
            razao_social="EMPRESA TESTE LTDA",
            tipo_parceiro=TipoParceiro.CLIENTE,
            regime_tributario=RegimeTributario.LUCRO_REAL,
            contribuinte_icms=True,
            uf_estabelecimento="RJ",
            cnae_principal="6201501",
            optante_simples=False,
            mei=False,
            ultima_atualizacao=datetime.now()
        )
    
    def test_determine_ufs_saida(self, classification_engine, documento_exemplo):
        """Testa determinação de UFs para operação de saída."""
        uf_origem, uf_destino = classification_engine._determine_ufs(
            documento_exemplo, TipoOperacao.SAIDA
        )
        
        assert uf_origem == "SP"  # Emitente
        assert uf_destino == "RJ"  # Destinatário
    
    def test_determine_ufs_entrada(self, classification_engine, documento_exemplo):
        """Testa determinação de UFs para operação de entrada."""
        uf_origem, uf_destino = classification_engine._determine_ufs(
            documento_exemplo, TipoOperacao.ENTRADA
        )
        
        assert uf_origem == "RJ"  # Destinatário (nossa empresa)
        assert uf_destino == "SP"  # Emitente (fornecedor)
    
    def test_match_exact_success(self, classification_engine, documento_exemplo, parceiro_exemplo):
        """Testa match exato bem-sucedido."""
        # Configura cache do engine
        classification_engine._cfop_mapping_cache = classification_engine.data_loader.load_cfop_ncm_mapping()
        
        result = classification_engine._match_exact(
            ncm="8471",
            uf_origem="SP",
            uf_destino="RJ",
            regime=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            documento=documento_exemplo,
            parceiro=parceiro_exemplo
        )
        
        assert result is not None
        assert result.cfop == "5102"
        assert result.score_confianca == 0.95
        assert "MATCH_EXACT" in result.regras_aplicadas
    
    def test_match_exact_no_match(self, classification_engine, documento_exemplo, parceiro_exemplo):
        """Testa match exato sem resultado."""
        classification_engine._cfop_mapping_cache = classification_engine.data_loader.load_cfop_ncm_mapping()
        
        result = classification_engine._match_exact(
            ncm="9999",  # NCM inexistente
            uf_origem="SP",
            uf_destino="RJ",
            regime=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            documento=documento_exemplo,
            parceiro=parceiro_exemplo
        )
        
        assert result is None
    
    def test_fallback_business_rules_saida(self, classification_engine):
        """Testa fallback com regras de negócio para saída."""
        result = classification_engine._fallback_business_rules(
            ncm="84713012",
            uf_origem="SP",
            uf_destino="RJ",
            regime=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            documento=None,
            parceiro=None
        )
        
        assert result.cfop == "6102"  # Venda interestadual
        assert result.conta_debito == "1.1.02.01.001"  # Clientes
        assert result.conta_credito == "4.1.01.01.001"  # Receita
        assert result.score_confianca == 0.50
        assert "FALLBACK_BUSINESS_RULES" in result.regras_aplicadas
    
    def test_fallback_business_rules_entrada(self, classification_engine):
        """Testa fallback com regras de negócio para entrada."""
        result = classification_engine._fallback_business_rules(
            ncm="84713012",
            uf_origem="SP",
            uf_destino="SP",  # Mesma UF = operação interna
            regime=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.ENTRADA,
            documento=None,
            parceiro=None
        )
        
        assert result.cfop == "1102"  # Compra interna
        assert result.conta_debito == "2.1.01.01.001"  # Fornecedores
        assert result.conta_credito == "1.1.01.01.001"  # Estoque
    
    def test_classify_full_flow(self, classification_engine, documento_exemplo, parceiro_exemplo):
        """Testa fluxo completo de classificação."""
        result = classification_engine.classify(
            documento=documento_exemplo,
            parceiro=parceiro_exemplo,
            tipo_operacao=TipoOperacao.SAIDA
        )
        
        assert result is not None
        assert result.cfop in ["5102", "6102"]  # Pode ser match exato ou fallback
        assert result.score_confianca > 0
        assert len(result.regras_aplicadas) > 0


class TestClassificadorContabilAgent:
    """Testes principais para ClassificadorContabilAgent."""
    
    @pytest.fixture
    def mock_data_loader(self):
        """Mock do DataLoader."""
        mock_loader = Mock(spec=DataLoader)
        
        mock_df = pd.DataFrame({
            'cfop': ['5102'],
            'ncm_prefix': ['8471'],
            'uf_origem': ['SP'],
            'uf_destino': ['RJ'],
            'regime_tributario': ['Lucro Real'],
            'conta_debito': ['1.1.02.01.001'],
            'conta_credito': ['4.1.01.01.001'],
            'observacoes': ['Teste']
        })
        
        mock_loader.load_cfop_ncm_mapping.return_value = mock_df
        return mock_loader
    
    @pytest.fixture
    def classificador_agent(self, mock_data_loader):
        """Agente classificador para testes."""
        return ClassificadorContabilAgent(mock_data_loader)
    
    @pytest.fixture
    def estado_completo(self, documento_fiscal_exemplo, dados_parceiro_exemplo):
        """Estado com dados completos para classificação."""
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento_fiscal_exemplo
        estado.dados_parceiro = dados_parceiro_exemplo
        return estado
    
    def test_agent_initialization(self, mock_data_loader):
        """Testa inicialização do agente."""
        agent = ClassificadorContabilAgent(mock_data_loader)
        
        assert agent.agent_name == "ClassificadorContabilAgent"
        assert agent.version == "1.0.0"
        assert agent.data_loader == mock_data_loader
        assert agent._classifications_count == 0
        assert agent._high_confidence_count == 0
        assert agent._fallback_count == 0
    
    def test_validate_classification_inputs_success(self, classificador_agent, estado_completo):
        """Testa validação bem-sucedida dos inputs."""
        # Não deve levantar exceção
        classificador_agent._validate_classification_inputs(estado_completo)
    
    def test_validate_no_documento_fiscal(self, classificador_agent):
        """Testa validação falhando sem documento fiscal."""
        estado = EstadoProcessamento()
        
        with pytest.raises(AgentValidationError) as exc_info:
            classificador_agent._validate_classification_inputs(estado)
        
        assert "DocumentoFiscal é obrigatório" in str(exc_info.value)
    
    def test_validate_no_dados_parceiro(self, classificador_agent, documento_fiscal_exemplo):
        """Testa validação falhando sem dados do parceiro."""
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento_fiscal_exemplo
        
        with pytest.raises(AgentValidationError) as exc_info:
            classificador_agent._validate_classification_inputs(estado)
        
        assert "DadosParceiro é obrigatório" in str(exc_info.value)
    
    def test_validate_no_itens(self, classificador_agent, dados_parceiro_exemplo):
        """Testa validação falhando sem itens no documento."""
        # Tenta criar DocumentoFiscal com lista vazia - deve falhar na validação Pydantic
        with pytest.raises(ValidationError) as exc_info:
            documento = DocumentoFiscal(
                numero_nfe="123",
                serie="1",
                cnpj_emitente=CNPJ(valor="12345678000190"),
                cnpj_destinatario=CNPJ(valor="98765432000123"),
                data_emissao=datetime.now(),
                valor_total=Dinheiro(valor=Decimal("1000.00")),
                tipo_operacao=TipoOperacao.SAIDA,
                uf_emitente="SP",
                uf_destinatario="RJ",
                itens=[],  # Lista vazia - deve falhar
                hash_xml="test"
            )
        
        assert "List should have at least 1 item" in str(exc_info.value)
    
    def test_determine_operation_type(self, classificador_agent, documento_fiscal_exemplo):
        """Testa determinação do tipo de operação."""
        tipo = classificador_agent._determine_operation_type(documento_fiscal_exemplo)
        assert tipo == documento_fiscal_exemplo.tipo_operacao
    
    def test_create_classificacao_fiscal(self, classificador_agent):
        """Testa criação de ClassificacaoFiscal."""
        result = ClassificationResult(
            cfop="5102",
            ncm="84713012",
            conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001",
            uf_origem="SP",
            uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.95,
            score_mapeamento=0.92,
            regras_aplicadas=["MATCH_EXACT"],
            observacoes="Teste"
        )
        
        classificacao = classificador_agent._create_classificacao_fiscal(result)
        
        assert isinstance(classificacao, ClassificacaoFiscal)
        assert classificacao.cfop_aplicado == "5102"
        assert classificacao.ncm_aplicado == "84713012"
        assert classificacao.regras_aplicadas == ["MATCH_EXACT"]
    
    def test_create_contas_contabeis(self, classificador_agent):
        """Testa criação de ContasContabeis."""
        result = ClassificationResult(
            cfop="5102",
            ncm="84713012",
            conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001",
            uf_origem="SP",
            uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL,
            tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.95,
            score_mapeamento=0.92,
            regras_aplicadas=["MATCH_EXACT"]
        )
        
        contas = classificador_agent._create_contas_contabeis(result)
        
        assert isinstance(contas, ContasContabeis)
        assert contas.conta_debito == "1.1.02.01.001"
        assert contas.conta_credito == "4.1.01.01.001"
        assert contas.natureza_debito == "Devedora"
        assert contas.natureza_credito == "Credora"
    
    def test_create_metricas_qualidade_high_confidence(self, classificador_agent):
        """Testa criação de métricas com alta confiança."""
        result = ClassificationResult(
            cfop="5102", ncm="84713012", conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001", uf_origem="SP", uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL, tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.95, score_mapeamento=0.92, regras_aplicadas=["MATCH_EXACT"]
        )
        
        metricas = classificador_agent._create_metricas_qualidade(result)
        
        assert isinstance(metricas, MetricasQualidade)
        assert metricas.score_confianca == 0.95
        assert not metricas.requer_revisao_manual
        assert metricas.motivo_baixa_confianca is None
    
    def test_create_metricas_qualidade_low_confidence(self, classificador_agent):
        """Testa criação de métricas com baixa confiança."""
        result = ClassificationResult(
            cfop="5102", ncm="84713012", conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001", uf_origem="SP", uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL, tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.65, score_mapeamento=0.70, regras_aplicadas=["FALLBACK"]
        )
        
        metricas = classificador_agent._create_metricas_qualidade(result)
        
        assert metricas.score_confianca == 0.65
        assert metricas.requer_revisao_manual
        assert metricas.motivo_baixa_confianca == "Score abaixo do threshold"
    
    def test_update_agent_metrics(self, classificador_agent):
        """Testa atualização de métricas do agente."""
        # High confidence result
        result_high = ClassificationResult(
            cfop="5102", ncm="84713012", conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001", uf_origem="SP", uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL, tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.95, score_mapeamento=0.92, regras_aplicadas=["MATCH_EXACT"]
        )
        
        # Fallback result
        result_fallback = ClassificationResult(
            cfop="5102", ncm="84713012", conta_debito="1.1.02.01.001",
            conta_credito="4.1.01.01.001", uf_origem="SP", uf_destino="RJ",
            regime_tributario=RegimeTributario.LUCRO_REAL, tipo_operacao=TipoOperacao.SAIDA,
            score_confianca=0.50, score_mapeamento=0.55, regras_aplicadas=["FALLBACK_BUSINESS_RULES"]
        )
        
        # Processa resultados
        classificador_agent._update_agent_metrics(result_high)
        classificador_agent._update_agent_metrics(result_fallback)
        
        assert classificador_agent._classifications_count == 2
        assert classificador_agent._high_confidence_count == 1
        assert classificador_agent._fallback_count == 1
    
    def test_get_agent_specific_metrics(self, classificador_agent):
        """Testa obtenção de métricas específicas do agente."""
        # Simula algumas classificações
        classificador_agent._classifications_count = 10
        classificador_agent._high_confidence_count = 8
        classificador_agent._fallback_count = 2
        
        metrics = classificador_agent.get_agent_specific_metrics()
        
        assert metrics["classifications_total"] == 10
        assert metrics["high_confidence_count"] == 8
        assert metrics["high_confidence_ratio_percent"] == 80.0
        assert metrics["fallback_count"] == 2
        assert metrics["fallback_ratio_percent"] == 20.0
        assert "agent_name" in metrics  # Verifica herança do BaseAgent
    
    def test_full_execution_success(self, classificador_agent, estado_completo):
        """Testa execução completa bem-sucedida."""
        resultado = classificador_agent.execute(estado_completo)
        
        # Verifica se campos foram preenchidos
        assert resultado.classificacao_fiscal is not None
        assert resultado.contas_contabeis is not None
        assert resultado.metricas_qualidade is not None
        
        # Verifica se agente foi adicionado ao histórico
        assert any("ClassificadorContabilAgent:" in entry for entry in resultado.historico_agentes)
        
        # Verifica status final
        assert resultado.status in [StatusProcessamento.CONCLUIDO, StatusProcessamento.REQUER_REVISAO]