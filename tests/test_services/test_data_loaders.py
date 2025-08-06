# tests/test_services/test_data_loaders.py
"""
Testes unitários para DataLoader - carregador de bases de dados CSV.
Testa cache, validações, performance e tratamento de erros.
"""

import pytest
import pandas as pd
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta

from services.data_loaders import (
    DataLoader, DataSourceConfig, CachedDataFrame, DataLoadError
)


class TestDataSourceConfig:
    """Testes para configuração de fonte de dados."""
    
    def test_config_creation(self):
        """Testa criação de configuração válida."""
        config = DataSourceConfig(
            file_path="test.csv",
            required_columns=["col1", "col2"],
            cache_ttl_seconds=1800,
            encoding="utf-8",
            delimiter=","
        )
        
        assert config.file_path == "test.csv"
        assert config.required_columns == ["col1", "col2"]
        assert config.cache_ttl_seconds == 1800
        assert config.encoding == "utf-8"
        assert config.delimiter == ","
    
    def test_config_defaults(self):
        """Testa valores padrão da configuração."""
        config = DataSourceConfig(
            file_path="test.csv",
            required_columns=["col1"]
        )
        
        assert config.cache_ttl_seconds == 3600
        assert config.encoding == "utf-8"
        assert config.delimiter == ","


class TestCachedDataFrame:
    """Testes para container de cache de DataFrame."""
    
    def test_cached_dataframe_creation(self):
        """Testa criação de CachedDataFrame."""
        df = pd.DataFrame({"col1": [1, 2, 3]})
        timestamp = datetime.now()
        
        cached = CachedDataFrame(df, timestamp)
        
        assert cached.timestamp == timestamp
        assert cached.access_count == 0
        assert cached.last_access == timestamp
        assert cached.data.equals(df)
    
    def test_is_expired_false(self):
        """Testa cache não expirado."""
        df = pd.DataFrame({"col1": [1, 2, 3]})
        cached = CachedDataFrame(df, datetime.now())
        
        # Cache de 1 hora não deve estar expirado
        assert not cached.is_expired(3600)
    
    def test_is_expired_true(self):
        """Testa cache expirado."""
        df = pd.DataFrame({"col1": [1, 2, 3]})
        old_timestamp = datetime.now() - timedelta(hours=2)
        cached = CachedDataFrame(df, old_timestamp)
        
        # Cache de 1 hora deve estar expirado
        assert cached.is_expired(3600)
    
    def test_access_tracking(self):
        """Testa rastreamento de acessos."""
        df = pd.DataFrame({"col1": [1, 2, 3]})
        cached = CachedDataFrame(df, datetime.now())
        
        # Primeiro acesso
        result1 = cached.access()
        assert cached.access_count == 1
        assert result1.equals(df)
        
        # Segundo acesso
        result2 = cached.access()
        assert cached.access_count == 2
        assert cached.last_access >= cached.timestamp


class TestDataLoader:
    """Testes principais para DataLoader."""
    
    @pytest.fixture
    def temp_data_dir(self):
        """Cria diretório temporário para testes."""
        with tempfile.TemporaryDirectory() as temp_dir:
            yield Path(temp_dir)
    
    @pytest.fixture
    def sample_cfop_csv(self, temp_data_dir):
        """Cria arquivo CSV de exemplo para testes."""
        csv_content = """cfop,ncm_prefix,uf_origem,uf_destino,regime_tributario,conta_debito,conta_credito,observacoes
5102,8471,SP,RJ,Lucro Real,1.1.02.01.001,4.1.01.01.001,Equipamentos de informática
6102,8471,SP,AM,Lucro Real,1.1.02.01.003,4.1.01.02.003,Benefícios fiscais aplicáveis"""
        
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        return csv_file
    
    @pytest.fixture
    def sample_parceiro_csv(self, temp_data_dir):
        """Cria arquivo CSV de parceiros para testes."""
        csv_content = """cnpj,razao_social,tipo_parceiro,regime_tributario,contribuinte_icms,uf_estabelecimento,cnae_principal
12345678000190,EMPRESA TESTE LTDA,cliente,Lucro Real,true,SP,6201501
98765432000123,FORNECEDOR TESTE SA,fornecedor,Simples Nacional,false,RJ,4711302"""
        
        csv_file = temp_data_dir / "parametros_parceiro.csv"
        csv_file.write_text(csv_content, encoding="utf-8")
        return csv_file
    
    def test_data_loader_initialization(self, temp_data_dir):
        """Testa inicialização do DataLoader."""
        loader = DataLoader(str(temp_data_dir))
        
        assert loader.data_dir == temp_data_dir
        assert loader._load_count == 0
        assert loader._cache_hits == 0
        assert loader._cache_misses == 0
        assert len(loader._configs) >= 2  # cfop_ncm_mapping e parametros_parceiro
    
    def test_load_cfop_ncm_mapping_success(self, temp_data_dir, sample_cfop_csv):
        """Testa carregamento bem-sucedido do mapeamento CFOP/NCM."""
        loader = DataLoader(str(temp_data_dir))
        
        df = loader.load_cfop_ncm_mapping()
        
        assert not df.empty
        assert len(df) == 2
        assert "cfop" in df.columns
        assert "ncm_prefix" in df.columns
        assert loader._load_count == 1
        assert loader._cache_misses == 1
        assert loader._cache_hits == 0
    
    def test_load_parametros_parceiro_success(self, temp_data_dir, sample_parceiro_csv):
        """Testa carregamento bem-sucedido dos parâmetros de parceiros."""
        loader = DataLoader(str(temp_data_dir))
        
        df = loader.load_parametros_parceiro()
        
        assert not df.empty
        assert len(df) == 2
        assert "cnpj" in df.columns
        assert "razao_social" in df.columns
        assert loader._load_count == 1
    
    def test_cache_hit_on_second_load(self, temp_data_dir, sample_cfop_csv):
        """Testa cache hit no segundo carregamento."""
        loader = DataLoader(str(temp_data_dir))
        
        # Primeiro carregamento
        df1 = loader.load_cfop_ncm_mapping()
        
        # Segundo carregamento (deve usar cache)
        df2 = loader.load_cfop_ncm_mapping()
        
        assert df1.equals(df2)
        assert loader._load_count == 1  # Apenas um carregamento real
        assert loader._cache_hits == 1
        assert loader._cache_misses == 1
    
    def test_data_cleaning(self, temp_data_dir):
        """Testa limpeza de dados."""
        # Cria CSV com dados que precisam de limpeza
        csv_content = """cfop,ncm_prefix,uf_origem,uf_destino,regime_tributario,conta_debito,conta_credito,observacoes
 5102 , 8471 , sp , rj ,Lucro Real,1.1.02.01.001,4.1.01.01.001,Test
"""
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        
        loader = DataLoader(str(temp_data_dir))
        df = loader.load_cfop_ncm_mapping()
        
        # Verifica se dados foram limpos
        assert df.iloc[0]["cfop"] == "5102"  # Espaços removidos
        assert df.iloc[0]["ncm_prefix"] == "8471"  # Espaços removidos
        assert df.iloc[0]["uf_origem"] == "SP"  # Convertido para maiúsculo
        assert df.iloc[0]["uf_destino"] == "RJ"  # Convertido para maiúsculo
    
    def test_file_not_found_error(self, temp_data_dir):
        """Testa erro quando arquivo não existe."""
        loader = DataLoader(str(temp_data_dir))
        
        with pytest.raises(DataLoadError) as exc_info:
            loader.load_cfop_ncm_mapping()
        
        assert "Erro ao carregar cfop_ncm_mapping" in str(exc_info.value)
    
    def test_empty_file_error(self, temp_data_dir):
        """Testa erro com arquivo vazio."""
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write("")
        
        loader = DataLoader(str(temp_data_dir))
        
        with pytest.raises(DataLoadError) as exc_info:
            loader.load_cfop_ncm_mapping()
        
        assert ("está vazio" in str(exc_info.value) or "No columns to parse" in str(exc_info.value))
    
    def test_missing_columns_error(self, temp_data_dir):
        """Testa erro com colunas obrigatórias ausentes."""
        # CSV sem todas as colunas obrigatórias
        csv_content = """cfop,ncm_prefix
5102,8471"""
        
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        
        loader = DataLoader(str(temp_data_dir))
        
        with pytest.raises(DataLoadError) as exc_info:
            loader.load_cfop_ncm_mapping()
        
        assert "Colunas obrigatórias ausentes" in str(exc_info.value)
    
    def test_clear_cache_specific(self, temp_data_dir, sample_cfop_csv):
        """Testa limpeza de cache específico."""
        loader = DataLoader(str(temp_data_dir))
        
        # Carrega dados para popular cache
        loader.load_cfop_ncm_mapping()
        assert len(loader._cache) == 1
        
        # Limpa cache específico
        loader.clear_cache("cfop_ncm_mapping")
        assert len(loader._cache) == 0
    
    def test_clear_cache_all(self, temp_data_dir, sample_cfop_csv, sample_parceiro_csv):
        """Testa limpeza de todo o cache."""
        loader = DataLoader(str(temp_data_dir))
        
        # Carrega múltiplas fontes
        loader.load_cfop_ncm_mapping()
        loader.load_parametros_parceiro()
        assert len(loader._cache) == 2
        
        # Limpa todo cache
        loader.clear_cache()
        assert len(loader._cache) == 0
    
    def test_cache_stats(self, temp_data_dir, sample_cfop_csv):
        """Testa estatísticas do cache."""
        loader = DataLoader(str(temp_data_dir))
        
        # Múltiplos carregamentos
        loader.load_cfop_ncm_mapping()  # Cache miss
        loader.load_cfop_ncm_mapping()  # Cache hit
        loader.load_cfop_ncm_mapping()  # Cache hit
        
        stats = loader.get_cache_stats()
        
        assert stats["cache_hits"] == 2
        assert stats["cache_misses"] == 1
        assert stats["hit_ratio_percent"] == 66.67
        assert stats["total_loads"] == 1
        assert "cfop_ncm_mapping" in stats["cached_sources"]


class TestDataLoaderEdgeCases:
    """Testes para casos edge do DataLoader."""
    
    def test_concurrent_access_thread_safety(self, temp_data_dir):
        """Testa thread safety do cache."""
        import threading
        
        # Cria arquivo CSV válido
        csv_content = """cfop,ncm_prefix,uf_origem,uf_destino,regime_tributario,conta_debito,conta_credito,observacoes
5102,8471,SP,RJ,Lucro Real,1.1.02.01.001,4.1.01.01.001,Test"""
        
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        
        loader = DataLoader(str(temp_data_dir))
        results = []
        
        def load_data():
            df = loader.load_cfop_ncm_mapping()
            results.append(len(df))
        
        # Cria múltiplas threads
        threads = [threading.Thread(target=load_data) for _ in range(5)]
        
        # Executa threads
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        # Verifica se todos obtiveram os mesmos dados
        assert all(result == 1 for result in results)
        assert len(results) == 5
    
    def test_corrupted_csv_handling(self, temp_data_dir):
        """Testa tratamento de CSV corrompido."""
        # CSV mal formado
        csv_content = """cfop,ncm_prefix,uf_origem,uf_destino,regime_tributario,conta_debito,conta_credito,observacoes
5102,"broken,csv"field,SP,RJ,Lucro Real,1.1.02.01.001,4.1.01.01.001,Test"""
        
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        
        loader = DataLoader(str(temp_data_dir))
        
        # Deve tentar carregar mas pode falhar graciosamente
        try:
            df = loader.load_cfop_ncm_mapping()
            # Se conseguir carregar, deve ter pelo menos as colunas básicas
            assert "cfop" in df.columns
        except DataLoadError:
            # Erro esperado para CSV corrompido
            pass
    
    def test_unknown_source_error(self, temp_data_dir):
        """Testa erro para fonte de dados desconhecida."""
        loader = DataLoader(str(temp_data_dir))
        
        with pytest.raises(DataLoadError) as exc_info:
            loader._load_data_source("fonte_inexistente")
        
        assert "Configuração não encontrada para: fonte_inexistente" in str(exc_info.value)
    
    def test_cache_expiration(self, temp_data_dir):
        """Testa expiração de cache."""
        # Cria arquivo CSV válido
        csv_content = """cfop,ncm_prefix,uf_origem,uf_destino,regime_tributario,conta_debito,conta_credito,observacoes
5102,8471,SP,RJ,Lucro Real,1.1.02.01.001,4.1.01.01.001,Test"""
        
        csv_file = os.path.join(temp_data_dir, "cfop_ncm_mapping.csv")
        with open(csv_file, 'w', encoding="utf-8") as f:
            f.write(csv_content)
        
        loader = DataLoader(str(temp_data_dir))
        
        # Carrega dados
        loader.load_cfop_ncm_mapping()
        
        # Simula expiração do cache
        cached_item = loader._cache["cfop_ncm_mapping"]
        cached_item.timestamp = datetime.now() - timedelta(hours=2)
        
        # Próximo carregamento deve recarregar do arquivo
        loader.load_cfop_ncm_mapping()
        
        # Deve ter carregado 2 vezes
        assert loader._load_count == 2