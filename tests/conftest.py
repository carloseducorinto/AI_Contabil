"""
Configuração global dos testes.
Carrega variáveis de ambiente e configura fixtures compartilhadas.
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from dotenv import load_dotenv

# === CONFIGURAÇÃO DE AMBIENTE ===
# Carrega variáveis do .env antes de qualquer teste ser executado
load_dotenv()

# Adiciona o diretório raiz do projeto ao Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# === IMPORTS DOS MÓDULOS DO PROJETO ===
from application.state import (
    CNPJ, Dinheiro, TipoOperacao, TipoParceiro, RegimeTributario,
    StatusProcessamento, ItemDocumentoFiscal, DocumentoFiscal,
    DadosParceiro, ClassificacaoFiscal, ContasContabeis,
    MetricasQualidade, MetadadosProcessamento, EstadoProcessamento,
    EstadoProcessamentoFactory
)

# === FIXTURES DE DADOS BÁSICOS ===

@pytest.fixture
def cnpj_valido():
    """CNPJ válido para testes"""
    return CNPJ(valor="12345678000190")

@pytest.fixture
def dinheiro_exemplo():
    """Valor monetário de exemplo"""
    return Dinheiro(valor=Decimal("1500.75"))

@pytest.fixture
def timestamp_exemplo():
    """Timestamp fixo para testes"""
    return datetime(2025, 1, 8, 19, 45, 30)

@pytest.fixture
def cnpj_parceiro():
    """CNPJ de parceiro para testes"""
    return CNPJ(valor="98765432000123")


@pytest.fixture
def item_fiscal_exemplo(dinheiro_exemplo):
    """Item de documento fiscal para testes"""
    return ItemDocumentoFiscal(
        descricao="Notebook Gamer",
        ncm="84713012",
        cfop="5102",
        quantidade=1.0,
        valor_unitario=dinheiro_exemplo,
        valor_total=dinheiro_exemplo
    )


@pytest.fixture
def dados_parceiro_exemplo(cnpj_parceiro, timestamp_exemplo):
    """Dados de parceiro para testes"""
    return DadosParceiro(
        cnpj=cnpj_parceiro,
        razao_social="TECH SOLUTIONS LTDA",
        tipo_parceiro=TipoParceiro.CLIENTE,
        regime_tributario=RegimeTributario.SIMPLES_NACIONAL,
        contribuinte_icms=True,
        uf_estabelecimento="SP",
        cnae_principal="6201501",
        optante_simples=True,
        mei=False,
        ultima_atualizacao=timestamp_exemplo
    )


@pytest.fixture
def documento_fiscal_exemplo(cnpj_valido, cnpj_parceiro, dinheiro_exemplo, 
                            item_fiscal_exemplo, timestamp_exemplo):
    """Documento fiscal completo para testes"""
    return DocumentoFiscal(
        numero_nfe="123456789",
        serie="1",
        cnpj_emitente=cnpj_valido,
        cnpj_destinatario=cnpj_parceiro,
        data_emissao=timestamp_exemplo,
        valor_total=dinheiro_exemplo,
        tipo_operacao=TipoOperacao.SAIDA,
        uf_emitente="SP",
        uf_destinatario="RJ",
        itens=[item_fiscal_exemplo],
        hash_xml="abc123def456"
    )


@pytest.fixture
def classificacao_fiscal_exemplo():
    """Classificação fiscal para testes"""
    return ClassificacaoFiscal(
        cfop_aplicado="5102",
        ncm_aplicado="84713012",
        uf_origem="SP",
        uf_destino="RJ",
        regime_tributario_aplicado=RegimeTributario.LUCRO_REAL,
        tipo_operacao_classificada=TipoOperacao.SAIDA,
        observacoes_fiscais="Aplicada regra para equipamentos de informática",
        regras_aplicadas=["REGRA_001", "REGRA_EQUIPAMENTOS_TI"],
        fonte_dados="cfop_ncm_mapping.csv"
    )


@pytest.fixture
def contas_contabeis_exemplo():
    """Contas contábeis para testes"""
    return ContasContabeis(
        conta_debito="1.1.02.01.001",
        conta_credito="4.1.01.01.001",
        descricao_debito="Clientes Diversos",
        descricao_credito="Vendas de Produtos",
        centro_custo="CC001",
        natureza_debito="Devedora",
        natureza_credito="Credora"
    )


@pytest.fixture
def metricas_qualidade_exemplo():
    """Métricas de qualidade para testes"""
    return MetricasQualidade(
        score_confianca=0.95,
        score_dados_entrada=0.98,
        score_mapeamento=0.92,
        score_validacao=0.96,
        requer_revisao_manual=False,
        dados_incompletos=False,
        regras_aplicadas_com_sucesso=True,
        validacao_cruzada_ok=True
    )


@pytest.fixture
def estado_processamento_exemplo(documento_fiscal_exemplo, dados_parceiro_exemplo,
                               classificacao_fiscal_exemplo, contas_contabeis_exemplo,
                               metricas_qualidade_exemplo):
    """Estado de processamento completo para testes"""
    return EstadoProcessamento(
        documento_xml_raw="<NFe>...</NFe>",
        documento_fiscal=documento_fiscal_exemplo,
        dados_parceiro=dados_parceiro_exemplo,
        classificacao_fiscal=classificacao_fiscal_exemplo,
        contas_contabeis=contas_contabeis_exemplo,
        metricas_qualidade=metricas_qualidade_exemplo
    )


# === FIXTURES PARA NOVOS TESTES ===

@pytest.fixture
def mock_pandas_dataframe():
    """DataFrame de exemplo para testes de DataLoader"""
    import pandas as pd
    return pd.DataFrame({
        'cfop': ['5102', '6102', '5101'],
        'ncm_prefix': ['8471', '8471', '8471'],
        'uf_origem': ['SP', 'SP', 'RJ'],
        'uf_destino': ['RJ', 'AM', 'SP'],
        'regime_tributario': ['Lucro Real', 'Simples Nacional', 'Lucro Real'],
        'conta_debito': ['1.1.02.01.001', '1.1.02.01.003', '1.1.02.01.002'],
        'conta_credito': ['4.1.01.01.001', '4.1.01.02.003', '4.1.01.01.001'],
        'observacoes': ['Equipamentos de informática', 'Benefícios fiscais aplicáveis', 'Operação dentro do estado']
    })


@pytest.fixture
def estado_basico_para_agente():
    """Estado básico para testes de agentes"""
    return EstadoProcessamento(
        documento_xml_raw="<test>xml</test>",
        status=StatusProcessamento.PENDENTE
    )


@pytest.fixture
def temp_data_dir(tmp_path):
    """Diretório temporário para testes que necessitam criar arquivos."""
    data_dir = tmp_path / "data_sources"
    data_dir.mkdir()
    
    # Criar arquivo CSV vazio para testes
    empty_csv = data_dir / "empty.csv"
    empty_csv.write_text("")
    
    # Criar arquivo CSV corrompido para testes
    corrupted_csv = data_dir / "corrupted.csv"
    corrupted_csv.write_text("invalid,csv\ndata,missing,quotes\n'unclosed,quote")
    
    # Criar arquivo CSV válido para testes
    valid_csv = data_dir / "test_mapping.csv"
    valid_csv.write_text("cfop,ncm_prefix,observacoes\n5102,8471,Teste\n")
    
    return str(data_dir)