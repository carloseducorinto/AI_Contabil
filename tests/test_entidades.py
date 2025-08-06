"""
Testes para Entidades de Domínio.
"""

import pytest
from datetime import datetime
from decimal import Decimal
from pydantic import ValidationError

from application.state import (
    ItemDocumentoFiscal, DocumentoFiscal, DadosParceiro,
    CNPJ, Dinheiro, TipoOperacao, TipoParceiro, RegimeTributario
)


class TestItemDocumentoFiscal:
    """Testes para ItemDocumentoFiscal"""
    
    def test_item_valido(self, dinheiro_exemplo):
        """Teste criação de item válido"""
        item = ItemDocumentoFiscal(
            descricao="Notebook",
            ncm="84713012",
            cfop="5102",
            quantidade=1.0,
            valor_unitario=dinheiro_exemplo,
            valor_total=dinheiro_exemplo
        )
        assert item.descricao == "Notebook"
        assert item.ncm == "84713012"
    
    def test_item_validacao_valor_total(self):
        """Teste validação cruzada do valor total"""
        valor_unitario = Dinheiro(valor=Decimal("100.00"))
        valor_total_errado = Dinheiro(valor=Decimal("300.00"))  # Deveria ser 200
        
        with pytest.raises(ValidationError) as exc_info:
            ItemDocumentoFiscal(
                descricao="Produto",
                ncm="84713012",
                cfop="5102",
                quantidade=2.0,
                valor_unitario=valor_unitario,
                valor_total=valor_total_errado
            )
        
        assert "não confere com quantidade" in str(exc_info.value)
    
    def test_item_ncm_invalido(self, dinheiro_exemplo):
        """Teste NCM inválido"""
        with pytest.raises(ValidationError):
            ItemDocumentoFiscal(
                descricao="Produto",
                ncm="123",  # Muito curto
                cfop="5102",
                quantidade=1.0,
                valor_unitario=dinheiro_exemplo,
                valor_total=dinheiro_exemplo
            )
    
    def test_item_imutavel(self, item_fiscal_exemplo):
        """Teste imutabilidade do item (frozen=True)"""
        with pytest.raises(ValidationError):
            item_fiscal_exemplo.descricao = "Nova descrição"


class TestDocumentoFiscal:
    """Testes para DocumentoFiscal"""
    
    def test_documento_valido(self, documento_fiscal_exemplo):
        """Teste criação de documento válido"""
        assert documento_fiscal_exemplo.numero_nfe == "123456789"
        assert documento_fiscal_exemplo.tipo_operacao == TipoOperacao.SAIDA
        assert len(documento_fiscal_exemplo.itens) == 1
    
    def test_documento_sem_itens(self, cnpj_valido, cnpj_parceiro, 
                                dinheiro_exemplo, timestamp_exemplo):
        """Teste documento sem itens (deve falhar)"""
        with pytest.raises(ValidationError) as exc_info:
            DocumentoFiscal(
                numero_nfe="123456789",
                serie="1",
                cnpj_emitente=cnpj_valido,
                cnpj_destinatario=cnpj_parceiro,
                data_emissao=timestamp_exemplo,
                valor_total=dinheiro_exemplo,
                tipo_operacao=TipoOperacao.SAIDA,
                uf_emitente="SP",
                uf_destinatario="RJ",
                itens=[],  # Lista vazia
                hash_xml="abc123"
            )
        
        assert "at least 1 item" in str(exc_info.value)
    
    def test_documento_uf_invalida(self, cnpj_valido, cnpj_parceiro,
                                  dinheiro_exemplo, item_fiscal_exemplo, 
                                  timestamp_exemplo):
        """Teste UF inválida"""
        with pytest.raises(ValidationError):
            DocumentoFiscal(
                numero_nfe="123456789",
                serie="1",
                cnpj_emitente=cnpj_valido,
                cnpj_destinatario=cnpj_parceiro,
                data_emissao=timestamp_exemplo,
                valor_total=dinheiro_exemplo,
                tipo_operacao=TipoOperacao.SAIDA,
                uf_emitente="XX",  # UF inválida
                uf_destinatario="RJ",
                itens=[item_fiscal_exemplo],
                hash_xml="abc123"
            )


class TestDadosParceiro:
    """Testes para DadosParceiro"""
    
    def test_parceiro_valido(self, dados_parceiro_exemplo):
        """Teste criação de parceiro válido"""
        assert dados_parceiro_exemplo.razao_social == "TECH SOLUTIONS LTDA"
        assert dados_parceiro_exemplo.tipo_parceiro == TipoParceiro.CLIENTE
        assert dados_parceiro_exemplo.situacao_ativa is True
    
    def test_parceiro_cnae_invalido(self, cnpj_parceiro, timestamp_exemplo):
        """Teste CNAE inválido"""
        with pytest.raises(ValidationError):
            DadosParceiro(
                cnpj=cnpj_parceiro,
                razao_social="Empresa Teste",
                tipo_parceiro=TipoParceiro.CLIENTE,
                regime_tributario=RegimeTributario.SIMPLES_NACIONAL,
                contribuinte_icms=True,
                uf_estabelecimento="SP",
                cnae_principal="123",  # Muito curto
                optante_simples=True,
                mei=False,
                ultima_atualizacao=timestamp_exemplo
            )
    
    def test_parceiro_imutavel(self, dados_parceiro_exemplo):
        """Teste imutabilidade do parceiro (frozen=True)"""
        with pytest.raises(ValidationError):
            dados_parceiro_exemplo.razao_social = "Nova razão social"