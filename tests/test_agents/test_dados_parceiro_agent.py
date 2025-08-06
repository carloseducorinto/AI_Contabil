# tests/test_agents/test_dados_parceiro_agent.py
"""
Testes para o DadosParceiroAgent.

Cobertura:
- Carregamento de dados por CNPJ
- Funcionamento do cache interno
- Tratamento de parceiro não encontrado
- Fallback para dados padrão
- Validações de entrada
- Métricas e observabilidade

Autor: Sistema de Agentes Contábeis
Data: 2024
"""

import pytest
import pandas as pd
from datetime import datetime
from unittest.mock import Mock, patch

from agents.dados_parceiro_agent import DadosParceiroAgent, DadosParceiroNotFoundError
from agents.base_agent import AgentValidationError, AgentProcessingError
from application.state import (
    EstadoProcessamento, 
    DocumentoFiscal, 
    DadosParceiro,
    CNPJ, 
    TipoParceiro,
    RegimeTributario,
    TipoOperacao,
    ItemDocumentoFiscal,
    Dinheiro
)
from services.data_loaders import DataLoader
from decimal import Decimal


class TestDadosParceiroAgent:
    """Testes para o DadosParceiroAgent."""

    @pytest.fixture
    def mock_data_loader(self):
        """Mock do DataLoader com dados de parceiros de teste."""
        mock_loader = Mock(spec=DataLoader)
        
        # Dados de teste do CSV
        dados_csv = pd.DataFrame([
            {
                'cnpj': '14200166000187',
                'razao_social': 'EMPRESA TESTE LTDA',
                'tipo_parceiro': 'cliente',
                'regime_tributario': 'simples_nacional',
                'contribuinte_icms': 'true',
                'uf_estabelecimento': 'SP',
                'cnae_principal': '6201501',
                'optante_simples': 'true',
                'mei': 'false',
                'situacao_ativa': 'true'
            },
            {
                'cnpj': '12345678000123',
                'razao_social': 'CLIENTE TESTE COMERCIAL LTDA',
                'tipo_parceiro': 'cliente',
                'regime_tributario': 'lucro_presumido',
                'contribuinte_icms': 'true',
                'uf_estabelecimento': 'RJ',
                'cnae_principal': '4789004',
                'optante_simples': 'false',
                'mei': 'false',
                'situacao_ativa': 'true'
            }
        ])
        
        mock_loader.load_parametros_parceiro.return_value = dados_csv
        return mock_loader

    @pytest.fixture
    def dados_parceiro_agent(self, mock_data_loader):
        """Instância do DadosParceiroAgent com DataLoader mockado."""
        return DadosParceiroAgent(data_loader=mock_data_loader)

    @pytest.fixture
    def documento_fiscal_saida(self):
        """DocumentoFiscal de exemplo para operação de saída."""
        item = ItemDocumentoFiscal(
            descricao="Produto Teste",
            ncm="12345678",
            cfop="5102",
            quantidade=1.0,
            valor_unitario=Dinheiro(valor=Decimal("100.00")),
            valor_total=Dinheiro(valor=Decimal("100.00"))
        )
        
        return DocumentoFiscal(
            numero_nfe="123456",
            serie="1",
            data_emissao=datetime.now(),
            cnpj_emitente=CNPJ(valor="98765432000111"),  # Nossa empresa
            cnpj_destinatario=CNPJ(valor="14200166000187"),  # Cliente (parceiro)
            tipo_operacao=TipoOperacao.SAIDA,
            uf_emitente="SP",
            uf_destinatario="SP",
            valor_total=Dinheiro(valor=Decimal("100.00")),
            itens=[item],
            hash_xml="abc123teste"
        )

    @pytest.fixture
    def documento_fiscal_entrada(self):
        """DocumentoFiscal de exemplo para operação de entrada."""
        item = ItemDocumentoFiscal(
            descricao="Produto Comprado",
            ncm="87654321",
            cfop="1102",
            quantidade=2.0,
            valor_unitario=Dinheiro(valor=Decimal("50.00")),
            valor_total=Dinheiro(valor=Decimal("100.00"))
        )
        
        return DocumentoFiscal(
            numero_nfe="654321",
            serie="2",
            data_emissao=datetime.now(),
            cnpj_emitente=CNPJ(valor="12345678000123"),  # Fornecedor (parceiro)
            cnpj_destinatario=CNPJ(valor="98765432000111"),  # Nossa empresa
            tipo_operacao=TipoOperacao.ENTRADA,
            uf_emitente="RJ",
            uf_destinatario="SP",
            valor_total=Dinheiro(valor=Decimal("100.00")),
            itens=[item],
            hash_xml="def456teste"
        )

    @pytest.fixture
    def estado_com_documento_saida(self, documento_fiscal_saida):
        """Estado com documento fiscal de saída."""
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento_fiscal_saida
        return estado

    @pytest.fixture
    def estado_com_documento_entrada(self, documento_fiscal_entrada):
        """Estado com documento fiscal de entrada."""
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento_fiscal_entrada
        return estado

    def test_inicializacao_agente(self, mock_data_loader):
        """Testa inicialização correta do agente."""
        agent = DadosParceiroAgent(data_loader=mock_data_loader, fallback_enabled=False)
        
        assert agent.data_loader == mock_data_loader
        assert agent.fallback_enabled == False
        assert agent.fonte_dados == "dados_parceiros.csv"
        assert agent._parceiros_encontrados == 0
        assert agent._parceiros_fallback == 0
        assert agent._cache_hits == 0
        assert agent._cache_parceiros is None

    def test_carregamento_parceiro_operacao_saida(self, dados_parceiro_agent, estado_com_documento_saida):
        """Testa carregamento de dados do cliente em operação de saída."""
        resultado = dados_parceiro_agent.execute(estado_com_documento_saida)
        
        # Verifica se o estado foi atualizado
        assert resultado.dados_parceiro is not None
        
        parceiro = resultado.dados_parceiro
        assert parceiro.cnpj.valor == "14200166000187"
        assert parceiro.razao_social == "EMPRESA TESTE LTDA"
        assert parceiro.tipo_parceiro == TipoParceiro.CLIENTE
        assert parceiro.regime_tributario == RegimeTributario.SIMPLES_NACIONAL
        assert parceiro.contribuinte_icms == True
        assert parceiro.uf_estabelecimento == "SP"
        assert parceiro.optante_simples == True
        assert parceiro.mei == False
        
        # Verifica métricas
        assert dados_parceiro_agent._parceiros_encontrados == 1
        assert dados_parceiro_agent._parceiros_fallback == 0

    def test_carregamento_parceiro_operacao_entrada(self, dados_parceiro_agent, estado_com_documento_entrada):
        """Testa carregamento de dados do fornecedor em operação de entrada."""
        resultado = dados_parceiro_agent.execute(estado_com_documento_entrada)
        
        # Verifica se o estado foi atualizado
        assert resultado.dados_parceiro is not None
        
        parceiro = resultado.dados_parceiro
        assert parceiro.cnpj.valor == "12345678000123"
        assert parceiro.razao_social == "CLIENTE TESTE COMERCIAL LTDA"
        assert parceiro.tipo_parceiro == TipoParceiro.CLIENTE
        assert parceiro.regime_tributario == RegimeTributario.LUCRO_PRESUMIDO
        assert parceiro.contribuinte_icms == True
        assert parceiro.uf_estabelecimento == "RJ"
        assert parceiro.optante_simples == False
        
        # Verifica métricas
        assert dados_parceiro_agent._parceiros_encontrados == 1

    def test_cache_funcionamento(self, dados_parceiro_agent, estado_com_documento_saida):
        """Testa funcionamento do cache interno."""
        # Primeira execução - carrega do CSV
        resultado1 = dados_parceiro_agent.execute(estado_com_documento_saida)
        assert dados_parceiro_agent._cache_hits == 0
        assert dados_parceiro_agent._cache_parceiros is not None
        
        # Segunda execução - deve usar cache
        resultado2 = dados_parceiro_agent.execute(estado_com_documento_saida)
        assert dados_parceiro_agent._cache_hits == 1
        
        # Ambos resultados devem ser iguais
        assert resultado1.dados_parceiro.cnpj == resultado2.dados_parceiro.cnpj

    def test_parceiro_nao_encontrado_com_fallback(self, mock_data_loader):
        """Testa comportamento quando parceiro não é encontrado (com fallback)."""
        agent = DadosParceiroAgent(data_loader=mock_data_loader, fallback_enabled=True)
        
        # Documento com CNPJ não presente no CSV
        item = ItemDocumentoFiscal(
            descricao="Teste",
            ncm="12345678",
            cfop="5102",
            quantidade=1.0,
            valor_unitario=Dinheiro(valor=Decimal("100.00")),
            valor_total=Dinheiro(valor=Decimal("100.00"))
        )
        
        documento = DocumentoFiscal(
            numero_nfe="999999",
            serie="1",
            data_emissao=datetime.now(),
            cnpj_emitente=CNPJ(valor="98765432000111"),
            cnpj_destinatario=CNPJ(valor="99999999000199"),  # CNPJ não existe no CSV
            tipo_operacao=TipoOperacao.SAIDA,
            uf_emitente="SP",
            uf_destinatario="SP",
            valor_total=Dinheiro(valor=Decimal("100.00")),
            itens=[item],
            hash_xml="fallback123"
        )
        
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento
        
        resultado = agent.execute(estado)
        
        # Deve criar dados de fallback
        assert resultado.dados_parceiro is not None
        parceiro = resultado.dados_parceiro
        assert parceiro.cnpj.valor == "99999999000199"
        assert parceiro.razao_social == "PARCEIRO NÃO CADASTRADO"
        assert parceiro.tipo_parceiro == TipoParceiro.CLIENTE
        assert parceiro.regime_tributario == RegimeTributario.LUCRO_PRESUMIDO
        
        # Verifica métricas
        assert agent._parceiros_encontrados == 0
        assert agent._parceiros_fallback == 1

    def test_parceiro_nao_encontrado_sem_fallback(self, mock_data_loader):
        """Testa comportamento quando parceiro não é encontrado (sem fallback)."""
        agent = DadosParceiroAgent(data_loader=mock_data_loader, fallback_enabled=False)
        
        # Documento com CNPJ não presente no CSV
        item = ItemDocumentoFiscal(
            descricao="Teste",
            ncm="12345678",
            cfop="5102",
            quantidade=1.0,
            valor_unitario=Dinheiro(valor=Decimal("100.00")),
            valor_total=Dinheiro(valor=Decimal("100.00"))
        )
        
        documento = DocumentoFiscal(
            numero_nfe="999999",
            serie="1",
            data_emissao=datetime.now(),
            cnpj_emitente=CNPJ(valor="98765432000111"),
            cnpj_destinatario=CNPJ(valor="99999999000199"),  # CNPJ não existe
            tipo_operacao=TipoOperacao.SAIDA,
            uf_emitente="SP",
            uf_destinatario="SP",
            valor_total=Dinheiro(valor=Decimal("100.00")),
            itens=[item],
            hash_xml="nofallback123"
        )
        
        estado = EstadoProcessamento()
        estado.documento_fiscal = documento
        
        # Deve lançar exceção
        with pytest.raises(AgentProcessingError) as exc_info:
            agent.execute(estado)
        
        assert "Dados do parceiro não encontrados" in str(exc_info.value)

    def test_validacao_entrada_sem_documento(self, dados_parceiro_agent):
        """Testa validação quando não há documento fiscal."""
        estado = EstadoProcessamento()
        
        with pytest.raises(AgentProcessingError) as exc_info:
            dados_parceiro_agent.execute(estado)
        
        assert "DocumentoFiscal é obrigatório" in str(exc_info.value)

    def test_parse_boolean_values(self, dados_parceiro_agent):
        """Testa conversão de valores booleanos."""
        # Testa diferentes representações de verdadeiro
        assert dados_parceiro_agent._parse_boolean(True) == True
        assert dados_parceiro_agent._parse_boolean("true") == True
        assert dados_parceiro_agent._parse_boolean("True") == True
        assert dados_parceiro_agent._parse_boolean("1") == True
        assert dados_parceiro_agent._parse_boolean("yes") == True
        assert dados_parceiro_agent._parse_boolean("sim") == True
        
        # Testa diferentes representações de falso
        assert dados_parceiro_agent._parse_boolean(False) == False
        assert dados_parceiro_agent._parse_boolean("false") == False
        assert dados_parceiro_agent._parse_boolean("False") == False
        assert dados_parceiro_agent._parse_boolean("0") == False
        assert dados_parceiro_agent._parse_boolean("no") == False

    def test_metricas_agente(self, dados_parceiro_agent, estado_com_documento_saida):
        """Testa coleta de métricas do agente."""
        # Executa algumas operações
        dados_parceiro_agent.execute(estado_com_documento_saida)
        dados_parceiro_agent.execute(estado_com_documento_saida)  # Cache hit
        
        metricas = dados_parceiro_agent.get_metrics()
        
        assert "parceiros_encontrados" in metricas
        assert "parceiros_fallback" in metricas
        assert "cache_hits" in metricas
        assert "taxa_encontrados" in metricas
        assert "fonte_dados" in metricas
        assert "fallback_enabled" in metricas
        
        assert metricas["parceiros_encontrados"] == 2
        assert metricas["cache_hits"] == 1
        assert metricas["fonte_dados"] == "dados_parceiros.csv"

    def test_limpar_cache(self, dados_parceiro_agent, estado_com_documento_saida):
        """Testa limpeza do cache."""
        # Carrega cache
        dados_parceiro_agent.execute(estado_com_documento_saida)
        assert dados_parceiro_agent._cache_parceiros is not None
        
        # Limpa cache
        dados_parceiro_agent.limpar_cache()
        assert dados_parceiro_agent._cache_parceiros is None
        assert dados_parceiro_agent._cache_hits == 0

    def test_erro_carregamento_csv(self, estado_com_documento_saida):
        """Testa tratamento de erro no carregamento do CSV."""
        mock_loader = Mock(spec=DataLoader)
        mock_loader.load_parametros_parceiro.side_effect = Exception("Erro ao carregar CSV")
        
        agent = DadosParceiroAgent(data_loader=mock_loader, fallback_enabled=False)
        
        with pytest.raises(AgentProcessingError) as exc_info:
            agent.execute(estado_com_documento_saida)
        
        assert "Erro ao carregar dados do parceiro" in str(exc_info.value)

    def test_update_agent_metrics_success(self, dados_parceiro_agent, estado_com_documento_saida):
        """Testa atualização de métricas em caso de sucesso."""
        resultado = dados_parceiro_agent.execute(estado_com_documento_saida)
        
        assert dados_parceiro_agent._execution_count == 1
        assert resultado.dados_parceiro is not None

    def test_update_agent_metrics_failure(self, dados_parceiro_agent):
        """Testa tratamento de erro em caso de falha."""
        estado = EstadoProcessamento()  # Estado sem documento fiscal
        
        with pytest.raises(AgentProcessingError):
            dados_parceiro_agent.execute(estado)
        
        # Em caso de falha, as métricas não são atualizadas no BaseAgent
        # Apenas verifica que a exceção foi lançada corretamente