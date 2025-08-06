"""
Testes de performance e casos extremos.
"""

import pytest
from decimal import Decimal
import time

from application.state import EstadoProcessamento, Dinheiro, CNPJ


class TestPerformance:
    """Testes de performance"""
    
    def test_criacao_estado_rapida(self):
        """Teste que criação de estado é rápida"""
        start_time = time.time()
        
        for _ in range(100):
            estado = EstadoProcessamento()
            assert estado.id_processamento is not None
        
        end_time = time.time()
        elapsed = end_time - start_time
        
        # Deve criar 100 estados em menos de 1 segundo
        assert elapsed < 1.0
    
    def test_validacao_cnpj_performance(self):
        """Teste performance de validação de CNPJ"""
        start_time = time.time()
        
        for i in range(1000):
            cnpj_str = f"{i:014d}"  # Formata como 14 dígitos
            cnpj = CNPJ(valor=cnpj_str)
            assert len(cnpj.valor) == 14
        
        end_time = time.time()
        elapsed = end_time - start_time
        
        # Deve validar 1000 CNPJs em menos de 1 segundo
        assert elapsed < 1.0


class TestEdgeCases:
    """Testes de casos extremos"""
    
    def test_dinheiro_precisao_maxima(self):
        """Teste valor monetário com máxima precisão"""
        valor_preciso = Decimal("999999999.999999999")
        dinheiro = Dinheiro(valor=valor_preciso)
        
        assert dinheiro.valor == valor_preciso
    
    def test_estado_com_muitos_agentes(self):
        """Teste estado com muitos agentes no histórico"""
        estado = EstadoProcessamento()
        
        # Adiciona muitos agentes
        for i in range(100):
            estado.adicionar_agente_ao_historico(f"Agente{i}")
        
        assert len(estado.historico_agentes) == 100
        assert "Agente99:" in estado.historico_agentes[-1]