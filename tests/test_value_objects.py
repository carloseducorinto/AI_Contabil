"""
Testes para Value Objects (CNPJ, Dinheiro).
"""

import pytest
from decimal import Decimal
from pydantic import ValidationError

from application.state import CNPJ, Dinheiro


class TestCNPJ:
    """Testes para Value Object CNPJ"""
    
    def test_cnpj_valido(self):
        """Teste criação de CNPJ válido"""
        cnpj = CNPJ(valor="12345678000190")
        assert cnpj.valor == "12345678000190"
    
    def test_cnpj_formatacao(self):
        """Teste formatação do CNPJ"""
        cnpj = CNPJ(valor="12345678000190")
        assert str(cnpj) == "12.345.678/0001-90"
    
    def test_cnpj_muito_curto(self):
        """Teste CNPJ com menos de 14 dígitos"""
        with pytest.raises(ValidationError) as exc_info:
            CNPJ(valor="123456789")
        
        assert "String should match pattern" in str(exc_info.value)
    
    def test_cnpj_muito_longo(self):
        """Teste CNPJ com mais de 14 dígitos"""
        with pytest.raises(ValidationError):
            CNPJ(valor="123456789001234")
    
    def test_cnpj_com_letras(self):
        """Teste CNPJ com caracteres não numéricos"""
        with pytest.raises(ValidationError):
            CNPJ(valor="1234567800019A")
    
    def test_cnpj_com_formatacao(self):
        """Teste CNPJ já formatado (deve falhar)"""
        with pytest.raises(ValidationError):
            CNPJ(valor="12.345.678/0001-90")


class TestDinheiro:
    """Testes para Value Object Dinheiro"""
    
    def test_dinheiro_valido(self):
        """Teste criação de valor monetário válido"""
        dinheiro = Dinheiro(valor=Decimal("1500.75"))
        assert dinheiro.valor == Decimal("1500.75")
        assert dinheiro.moeda == "BRL"
    
    def test_dinheiro_com_moeda_customizada(self):
        """Teste valor monetário com moeda diferente"""
        dinheiro = Dinheiro(valor=Decimal("100.00"), moeda="USD")
        assert dinheiro.moeda == "USD"
    
    def test_dinheiro_zero(self):
        """Teste valor monetário zero (deve ser válido)"""
        dinheiro = Dinheiro(valor=Decimal("0.00"))
        assert dinheiro.valor == Decimal("0.00")
    
    def test_dinheiro_negativo(self):
        """Teste valor monetário negativo (deve falhar)"""
        with pytest.raises(ValidationError) as exc_info:
            Dinheiro(valor=Decimal("-100.00"))
        
        assert "Valor deve ser positivo" in str(exc_info.value)
    
    def test_dinheiro_precisao_decimal(self):
        """Teste precisão decimal"""
        valor = Decimal("1234.56789")
        dinheiro = Dinheiro(valor=valor)
        assert dinheiro.valor == valor  # Mantém precisão total