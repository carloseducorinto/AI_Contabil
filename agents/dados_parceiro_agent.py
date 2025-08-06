# agents/dados_parceiro_agent.py
"""
DadosParceiroAgent - Agente responsável por carregar dados do parceiro comercial.

Este agente busca informações cadastrais e fiscais do parceiro baseado no CNPJ
extraído do documento fiscal, utilizando uma fonte de dados local (CSV) que pode
ser expandida para integrar com APIs externas (Receita Federal, Sintegra, etc.).

Funcionalidades:
- Carregamento de dados de parceiro por CNPJ
- Cache interno para melhor performance
- Fallback para dados padrão quando parceiro não encontrado
- Logging detalhado de operações
- Validação de dados fiscais

Autor: Sistema de Agentes Contábeis
Data: 2024
"""

from datetime import datetime
from typing import Optional, Dict, Any
import pandas as pd

from agents.base_agent import BaseAgent, AgentValidationError, AgentProcessingError
from application.state import (
    EstadoProcessamento, 
    DadosParceiro, 
    CNPJ,
    TipoParceiro,
    RegimeTributario
)
from services.data_loaders import DataLoader


class DadosParceiroNotFoundError(Exception):
    """Exceção levantada quando dados do parceiro não são encontrados."""
    
    def __init__(self, cnpj: str, agent_name: str = "DadosParceiroAgent"):
        self.cnpj = cnpj
        self.agent_name = agent_name
        super().__init__(f"[{agent_name}] Dados do parceiro não encontrados para CNPJ: {cnpj}")


class DadosParceiroAgent(BaseAgent):
    """
    Agente responsável por carregar dados cadastrais e fiscais de parceiros comerciais.
    
    Este agente atua como um serviço de enrichment de dados, buscando informações
    detalhadas sobre o parceiro com base no CNPJ identificado no documento fiscal.
    
    Fluxo de execução:
    1. Extrai CNPJ do destinatário/emitente do documento fiscal
    2. Consulta fonte de dados local (CSV)
    3. Constrói objeto DadosParceiro com dados encontrados
    4. Aplica fallback para parceiro padrão se não encontrado
    5. Atualiza estado com dados do parceiro
    
    Configurações:
    - data_loader: Injetado para facilitar testes
    - fonte_dados: Nome do arquivo CSV (padrão: 'dados_parceiros.csv')
    - fallback_enabled: Se deve usar dados padrão quando não encontrado
    
    Exemplos de uso:
        # Uso básico
        agent = DadosParceiroAgent()
        estado_atualizado = agent.execute(estado)
        
        # Com data loader customizado (para testes)
        agent = DadosParceiroAgent(data_loader=mock_loader)
        
        # Com fallback desabilitado
        agent = DadosParceiroAgent(fallback_enabled=False)
    """
    
    def __init__(self, data_loader: Optional[DataLoader] = None, fallback_enabled: bool = True):
        """
        Inicializa o DadosParceiroAgent.
        
        Args:
            data_loader: DataLoader injetado (opcional, para testes)
            fallback_enabled: Se deve usar dados padrão quando não encontrado
        """
        super().__init__(agent_name="DadosParceiroAgent")
        
        # Dependency injection para testabilidade
        self.data_loader = data_loader or DataLoader()
        self.fallback_enabled = fallback_enabled
        self.fonte_dados = "dados_parceiros.csv"
        
        # Métricas específicas do agente
        self._parceiros_encontrados = 0
        self._parceiros_fallback = 0
        self._cache_hits = 0
        
        # Cache interno para dados de parceiros (evita recarregar CSV a cada execução)
        self._cache_parceiros: Optional[pd.DataFrame] = None
        
        self.logger.info("DadosParceiroAgent inicializado com sucesso", extra={
            "fallback_enabled": fallback_enabled,
            "fonte_dados": self.fonte_dados
        })

    def _execute_core_logic(self, estado: EstadoProcessamento) -> EstadoProcessamento:
        """
        Lógica principal: carrega dados do parceiro baseado no CNPJ do documento fiscal.
        
        Args:
            estado: Estado atual do processamento
            
        Returns:
            EstadoProcessamento: Estado atualizado com dados do parceiro
            
        Raises:
            AgentValidationError: Se documento fiscal não estiver presente
            AgentProcessingError: Se falhar ao carregar dados do parceiro
        """
        self.logger.info("Iniciando carregamento de dados do parceiro")
        
        # Validações de entrada
        self._validar_entrada(estado)
        
        # Extrai CNPJ do parceiro a ser consultado
        cnpj_parceiro = self._extrair_cnpj_parceiro(estado)
        
        self.logger.info("CNPJ do parceiro identificado", extra={
            "cnpj_parceiro": cnpj_parceiro.valor,
            "tipo_operacao": estado.documento_fiscal.tipo_operacao.value
        })
        
        # Carrega dados do parceiro
        dados_parceiro = self._carregar_dados_parceiro(cnpj_parceiro)
        
        # Atualiza estado
        estado_atualizado = estado.model_copy()
        estado_atualizado.dados_parceiro = dados_parceiro
        
        self.logger.info("Dados do parceiro carregados com sucesso", extra={
            "cnpj_parceiro": dados_parceiro.cnpj.valor,
            "razao_social": dados_parceiro.razao_social,
            "regime_tributario": dados_parceiro.regime_tributario.value,
            "tipo_parceiro": dados_parceiro.tipo_parceiro.value
        })
        
        return estado_atualizado

    def _validar_entrada(self, estado: EstadoProcessamento) -> None:
        """
        Valida se o estado possui documento fiscal necessário.
        
        Args:
            estado: Estado a ser validado
            
        Raises:
            AgentValidationError: Se documento fiscal não estiver presente
        """
        if not estado.documento_fiscal:
            raise AgentValidationError(
                "DocumentoFiscal é obrigatório para carregar dados do parceiro",
                self.agent_name
            )
        
        documento = estado.documento_fiscal
        
        if not documento.cnpj_emitente or not documento.cnpj_destinatario:
            raise AgentValidationError(
                "CNPJs de emitente e destinatário são obrigatórios",
                self.agent_name
            )

    def _extrair_cnpj_parceiro(self, estado: EstadoProcessamento) -> CNPJ:
        """
        Extrai o CNPJ do parceiro relevante baseado no tipo de operação.
        
        Para operações de SAIDA (vendemos): parceiro = destinatário
        Para operações de ENTRADA (compramos): parceiro = emitente
        
        Args:
            estado: Estado com documento fiscal
            
        Returns:
            CNPJ: CNPJ do parceiro comercial
        """
        documento = estado.documento_fiscal
        
        if documento.tipo_operacao.value == "saida":
            # Vendemos para o destinatário - ele é nosso cliente
            return documento.cnpj_destinatario
        else:
            # Compramos do emitente - ele é nosso fornecedor
            return documento.cnpj_emitente

    def _carregar_dados_parceiro(self, cnpj_parceiro: CNPJ) -> DadosParceiro:
        """
        Carrega dados do parceiro da fonte de dados.
        
        Args:
            cnpj_parceiro: CNPJ do parceiro a ser consultado
            
        Returns:
            DadosParceiro: Dados encontrados ou dados de fallback
            
        Raises:
            AgentProcessingError: Se falhar ao carregar dados e fallback estiver desabilitado
        """
        try:
            # Carrega CSV se não estiver em cache
            if self._cache_parceiros is None:
                self.logger.info("Carregando dados de parceiros do CSV", extra={
                    "fonte": self.fonte_dados
                })
                dados_csv = self.data_loader.load_parametros_parceiro()
                self._cache_parceiros = dados_csv
            else:
                self._cache_hits += 1
                self.logger.debug("Usando cache de dados de parceiros")
            
            # Busca parceiro específico
            parceiro_row = self._buscar_parceiro_no_csv(cnpj_parceiro)
            
            if parceiro_row is not None:
                self._parceiros_encontrados += 1
                return self._construir_dados_parceiro_do_csv(parceiro_row)
            else:
                # Parceiro não encontrado - usar fallback se habilitado
                if self.fallback_enabled:
                    self._parceiros_fallback += 1
                    self.logger.warning("Parceiro não encontrado, usando dados padrão", extra={
                        "cnpj_parceiro": cnpj_parceiro.valor
                    })
                    return self._criar_dados_parceiro_fallback(cnpj_parceiro)
                else:
                    raise DadosParceiroNotFoundError(cnpj_parceiro.valor, self.agent_name)
        
        except Exception as e:
            if isinstance(e, DadosParceiroNotFoundError):
                raise AgentProcessingError(str(e), self.agent_name, {"cnpj": cnpj_parceiro.valor})
            else:
                error_msg = f"Erro ao carregar dados do parceiro: {str(e)}"
                self.logger.error("Falha no carregamento de dados do parceiro", extra={
                    "cnpj_parceiro": cnpj_parceiro.valor,
                    "erro": str(e)
                })
                raise AgentProcessingError(error_msg, self.agent_name, {"original_error": str(e)})

    def _buscar_parceiro_no_csv(self, cnpj_parceiro: CNPJ) -> Optional[pd.Series]:
        """
        Busca dados do parceiro no DataFrame do CSV.
        
        Args:
            cnpj_parceiro: CNPJ a ser buscado
            
        Returns:
            Optional[pd.Series]: Linha encontrada ou None
        """
        # Remove formatação do CNPJ para busca
        cnpj_limpo = cnpj_parceiro.valor.replace(".", "").replace("/", "").replace("-", "")
        
        # Busca no DataFrame (CNPJ pode estar com ou sem formatação)
        mask = (
            (self._cache_parceiros['cnpj'] == cnpj_limpo) |
            (self._cache_parceiros['cnpj'] == cnpj_parceiro.valor)
        )
        
        resultados = self._cache_parceiros[mask]
        
        if len(resultados) > 0:
            return resultados.iloc[0]  # Retorna primeiro resultado
        
        return None

    def _construir_dados_parceiro_do_csv(self, row: pd.Series) -> DadosParceiro:
        """
        Constrói objeto DadosParceiro a partir de linha do CSV.
        
        Args:
            row: Linha do DataFrame com dados do parceiro
            
        Returns:
            DadosParceiro: Objeto construído
        """
        # Converte valores booleanos (podem vir como string do CSV)
        contribuinte_icms = self._parse_boolean(row['contribuinte_icms'])
        optante_simples = self._parse_boolean(row['optante_simples'])
        mei = self._parse_boolean(row['mei'])
        situacao_ativa = self._parse_boolean(row['situacao_ativa'])
        
        return DadosParceiro(
            cnpj=CNPJ(valor=str(row['cnpj'])),
            razao_social=str(row['razao_social']),
            tipo_parceiro=TipoParceiro(row['tipo_parceiro']),
            regime_tributario=RegimeTributario(row['regime_tributario']),
            contribuinte_icms=contribuinte_icms,
            uf_estabelecimento=str(row['uf_estabelecimento']),
            cnae_principal=str(row['cnae_principal']),
            optante_simples=optante_simples,
            mei=mei,
            ultima_atualizacao=datetime.utcnow(),  # Timestamp atual
            situacao_ativa=situacao_ativa
        )

    def _criar_dados_parceiro_fallback(self, cnpj_parceiro: CNPJ) -> DadosParceiro:
        """
        Cria dados padrão para parceiro não encontrado.
        
        Args:
            cnpj_parceiro: CNPJ do parceiro
            
        Returns:
            DadosParceiro: Dados padrão seguros para classificação
        """
        return DadosParceiro(
            cnpj=cnpj_parceiro,
            razao_social="PARCEIRO NÃO CADASTRADO",
            tipo_parceiro=TipoParceiro.CLIENTE,  # Padrão conservador
            regime_tributario=RegimeTributario.LUCRO_PRESUMIDO,  # Regime mais comum
            contribuinte_icms=True,  # Padrão conservador (assume contribuinte)
            uf_estabelecimento="SP",  # Padrão (pode ser sobrescrito por regras)
            cnae_principal="0000000",  # CNAE genérico
            optante_simples=False,  # Padrão conservador
            mei=False,  # Padrão conservador
            ultima_atualizacao=datetime.utcnow(),
            situacao_ativa=True
        )

    def _parse_boolean(self, value) -> bool:
        """
        Converte valores do CSV para boolean.
        
        Args:
            value: Valor a ser convertido
            
        Returns:
            bool: Valor convertido
        """
        if isinstance(value, bool):
            return value
        
        if isinstance(value, str):
            return value.lower() in ('true', '1', 'yes', 'sim', 'verdadeiro')
        
        return bool(value)

    def get_metrics(self) -> Dict[str, Any]:
        """
        Retorna métricas específicas do DadosParceiroAgent.
        
        Returns:
            Dict[str, Any]: Métricas do agente
        """
        metricas_base = super().get_metrics()
        
        metricas_especificas = {
            "parceiros_encontrados": self._parceiros_encontrados,
            "parceiros_fallback": self._parceiros_fallback,
            "cache_hits": self._cache_hits,
            "taxa_encontrados": (
                self._parceiros_encontrados / max(1, self._execution_count) * 100
                if self._execution_count > 0 else 0
            ),
            "fonte_dados": self.fonte_dados,
            "fallback_enabled": self.fallback_enabled
        }
        
        metricas_base.update(metricas_especificas)
        return metricas_base

    def limpar_cache(self) -> None:
        """Limpa o cache interno de dados de parceiros."""
        self._cache_parceiros = None
        self._cache_hits = 0
        self.logger.info("Cache de dados de parceiros limpo")