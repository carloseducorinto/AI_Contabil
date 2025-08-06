# agents/base_agent.py
"""
Classe base abstrata para todos os agentes contábeis.
Implementação profissional com logging centralizado, observabilidade e padrões enterprise.

Este módulo define a infraestrutura comum que todos os agentes especializados
devem herdar, garantindo consistência, observabilidade e manutenibilidade.

Principais recursos:
- Logging estruturado centralizado
- Observabilidade com tracing distribuído
- Tratamento robusto de erros
- Métricas de performance automáticas
- Validações em múltiplas camadas
- Dependency injection para testabilidade
"""

# === IMPORTS PADRÃO PYTHON ===
import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional, Type, TypeVar
from uuid import UUID

# === IMPORTS PYDANTIC ===
from pydantic import BaseModel, ValidationError

# === IMPORTS DO PROJETO ===
from application.state import (
    EstadoProcessamento, StatusProcessamento, MetricasQualidade,
    MetadadosProcessamento
)

# === TYPE HINTS ===
T = TypeVar('T', bound=BaseModel)


class AgentError(Exception):
    """Exceção base para erros em agentes contábeis."""
    
    def __init__(self, message: str, agent_name: str, context: Optional[Dict[str, Any]] = None):
        self.message = message
        self.agent_name = agent_name
        self.context = context or {}
        super().__init__(f"[{agent_name}] {message}")


class AgentValidationError(AgentError):
    """Erro de validação específico de agentes."""
    pass


class AgentProcessingError(AgentError):
    """Erro de processamento específico de agentes."""
    pass


class BaseAgent(ABC):
    """
    Classe base abstrata para todos os agentes contábeis.
    
    Fornece infraestrutura comum para:
    - Logging estruturado com contexto
    - Observabilidade e tracing distribuído
    - Tratamento padronizado de erros
    - Métricas de performance automáticas
    - Validações em múltiplas camadas
    - Lifecycle management (init, execute, cleanup)
    
    Exemplo de uso:
        class MeuAgent(BaseAgent):
            def _execute_core_logic(self, estado: EstadoProcessamento) -> EstadoProcessamento:
                # Implementar lógica específica
                return estado
    
    Todas as implementações filhas devem seguir o Template Method Pattern,
    implementando apenas `_execute_core_logic()` com sua lógica específica.
    """
    
    def __init__(self, agent_name: str, version: str = "1.0.0"):
        """
        Inicializa o agente base com configurações essenciais.
        
        Args:
            agent_name: Nome único do agente (ex: "ClassificadorContabilAgent")
            version: Versão semântica do agente (ex: "1.2.3")
        """
        self.agent_name = agent_name
        self.version = version
        
        # Configura logger específico para este agente
        self.logger = self._setup_logger()
        
        # Métricas de execução
        self._execution_count = 0
        self._total_execution_time_ms = 0
        self._last_execution_time_ms = 0
        
        # Log de inicialização
        self.logger.info(
            "Agente inicializado",
            extra={
                "agent_name": self.agent_name,
                "version": self.version,
                "timestamp": datetime.utcnow().isoformat()
            }
        )
    
    def _setup_logger(self) -> logging.Logger:
        """
        Configura logger estruturado específico para o agente.
        Agora grava apenas em arquivo, sem exibir no terminal.
        """
        logger = logging.getLogger(f"agents.{self.agent_name}")

        if logger.handlers:
            return logger  # Evita reconfiguração duplicada

        logger.setLevel(logging.INFO)

        # === Formato estruturado ===
        formatter = logging.Formatter(
            fmt='%(asctime)s | %(levelname)-8s | %(name)s | %(message)s | %(pathname)s:%(lineno)d',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # === Handler apenas para arquivo ===
        os.makedirs("logs", exist_ok=True)
        file_handler = logging.FileHandler(f"logs/{self.agent_name}.log", mode='a', encoding='utf-8')
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        logger.propagate = False
        return logger


    def execute(self, estado: EstadoProcessamento) -> EstadoProcessamento:
        """
        Executa o agente seguindo o Template Method Pattern.
        
        Este método orquestra todo o ciclo de vida da execução:
        1. Validações de entrada
        2. Preparação e observabilidade
        3. Execução da lógica core (implementada pelas classes filhas)
        4. Validações de saída
        5. Métricas e cleanup
        
        Args:
            estado: Estado compartilhado atual do processamento
            
        Returns:
            Estado atualizado após processamento do agente
            
        Raises:
            AgentValidationError: Se validações falharem
            AgentProcessingError: Se processamento falhar
        """
        start_time = time.time()
        
        # Inicializa execution_id como None para evitar erro em caso de falha inicial
        execution_id = None
        
        try:
            # === 1. VALIDAÇÕES DE ENTRADA ===
            self._validate_input(estado)
            
            # Agora é seguro acessar metadados
            execution_id = estado.metadados_processamento.trace_id
            
            # === 2. PREPARAÇÃO E OBSERVABILIDADE ===
            self._setup_execution_context(estado)
            
            # === 3. EXECUÇÃO DA LÓGICA CORE ===
            self.logger.info(
                "Iniciando processamento",
                extra={
                    "execution_id": str(execution_id),
                    "estado_id": str(estado.id_processamento),
                    "status_entrada": estado.status.value if hasattr(estado.status, 'value') else str(estado.status)
                }
            )
            
            # Delega para implementação específica (Template Method)
            estado_atualizado = self._execute_core_logic(estado)
            
            # === 4. VALIDAÇÕES DE SAÍDA ===
            self._validate_output(estado_atualizado)
            
            # === 5. FINALIZAÇÃO E MÉTRICAS ===
            execution_time_ms = int((time.time() - start_time) * 1000)
            self._update_metrics(execution_time_ms)
            self._finalize_execution(estado_atualizado, execution_time_ms)
            
            self.logger.info(
                "Processamento concluído com sucesso",
                extra={
                    "execution_id": str(execution_id),
                    "execution_time_ms": execution_time_ms,
                    "status_saida": estado_atualizado.status.value if hasattr(estado_atualizado.status, 'value') else str(estado_atualizado.status)
                }
            )
            
            return estado_atualizado
            
        except ValidationError as e:
            error_msg = f"Erro de validação: {str(e)}"
            self.logger.error(
                error_msg,
                extra={
                    "execution_id": str(execution_id) if execution_id else "unknown",
                    "error_type": "ValidationError",
                    "error_details": str(e)
                }
            )
            raise AgentValidationError(error_msg, self.agent_name, {"validation_error": str(e)})
            
        except Exception as e:
            error_msg = f"Erro durante processamento: {str(e)}"
            self.logger.error(
                error_msg,
                extra={
                    "execution_id": str(execution_id) if execution_id else "unknown",
                    "error_type": type(e).__name__,
                    "error_details": str(e)
                },
                exc_info=True
            )
            raise AgentProcessingError(error_msg, self.agent_name, {"original_error": str(e)})
    
    def _validate_input(self, estado: EstadoProcessamento) -> None:
        """
        Valida o estado de entrada antes do processamento.
        
        Validações comuns a todos os agentes:
        - Estado não é None
        - ID de processamento válido
        - Status permite processamento
        
        Args:
            estado: Estado a ser validado
            
        Raises:
            AgentValidationError: Se validações falharem
        """
        if estado is None:
            raise AgentValidationError("Estado não pode ser None", self.agent_name)
        
        if not isinstance(estado, EstadoProcessamento):
            raise AgentValidationError(
                f"Estado deve ser do tipo EstadoProcessamento, recebido: {type(estado)}", 
                self.agent_name
            )
        
        if not estado.id_processamento:
            raise AgentValidationError("ID de processamento é obrigatório", self.agent_name)
        
        # Status deve permitir processamento
        status_bloqueados = {StatusProcessamento.ERRO, StatusProcessamento.CONCLUIDO}
        if estado.status in status_bloqueados:
            status_value = estado.status.value if hasattr(estado.status, 'value') else str(estado.status)
            raise AgentValidationError(
                f"Não é possível processar estado com status: {status_value}",
                self.agent_name
            )
    
    def _setup_execution_context(self, estado: EstadoProcessamento) -> None:
        """
        Prepara o contexto de execução com observabilidade.
        
        Args:
            estado: Estado atual para configurar contexto
        """
        # Atualiza status para EM_PROCESSAMENTO
        estado.status = StatusProcessamento.EM_PROCESSAMENTO
        
        # Adiciona agente ao histórico
        estado.adicionar_agente_ao_historico(self.agent_name)
        
        # Atualiza metadados de versão
        estado.metadados_processamento.versao_agente = self.version
    
    @abstractmethod
    def _execute_core_logic(self, estado: EstadoProcessamento) -> EstadoProcessamento:
        """
        Implementa a lógica específica do agente.
        
        Este método DEVE ser implementado por todas as classes filhas
        com a lógica específica de cada agente.
        
        Args:
            estado: Estado atual do processamento
            
        Returns:
            Estado atualizado após processamento específico
            
        Raises:
            NotImplementedError: Se não implementado pela classe filha
        """
        raise NotImplementedError(f"Agente {self.agent_name} deve implementar _execute_core_logic()")
    
    def _validate_output(self, estado: EstadoProcessamento) -> None:
        """
        Valida o estado de saída após processamento.
        
        Validações comuns de saída:
        - Estado continua válido
        - Agente foi adicionado ao histórico
        - Metadados foram atualizados
        
        Args:
            estado: Estado processado a ser validado
            
        Raises:
            AgentValidationError: Se validações falharem
        """
        if estado is None:
            raise AgentValidationError("Estado de saída não pode ser None", self.agent_name)
        
        # Verifica se agente foi adicionado ao histórico
        agente_no_historico = any(
            entry.startswith(f"{self.agent_name}:") 
            for entry in estado.historico_agentes
        )
        
        if not agente_no_historico:
            raise AgentValidationError(
                f"Agente {self.agent_name} não foi adicionado ao histórico",
                self.agent_name
            )
    
    def _update_metrics(self, execution_time_ms: int) -> None:
        """
        Atualiza métricas de performance do agente.
        
        Args:
            execution_time_ms: Tempo de execução em milissegundos
        """
        self._execution_count += 1
        self._total_execution_time_ms += execution_time_ms
        self._last_execution_time_ms = execution_time_ms
    
    def _finalize_execution(self, estado: EstadoProcessamento, execution_time_ms: int) -> None:
        """
        Finaliza a execução atualizando metadados finais.
        
        Args:
            estado: Estado processado
            execution_time_ms: Tempo total de execução
        """
        # Atualiza tempo de processamento nos metadados
        if estado.metadados_processamento.tempo_processamento_ms is None:
            estado.metadados_processamento.tempo_processamento_ms = execution_time_ms
        else:
            # Acumula tempo se outros agentes já processaram
            estado.metadados_processamento.tempo_processamento_ms += execution_time_ms
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Retorna métricas de performance do agente.
        
        Returns:
            Dictionary com métricas de execução
        """
        avg_time = (
            self._total_execution_time_ms / self._execution_count 
            if self._execution_count > 0 else 0
        )
        
        return {
            "agent_name": self.agent_name,
            "version": self.version,
            "execution_count": self._execution_count,
            "total_execution_time_ms": self._total_execution_time_ms,
            "average_execution_time_ms": round(avg_time, 2),
            "last_execution_time_ms": self._last_execution_time_ms
        }
    
    def __str__(self) -> str:
        """Representação string do agente."""
        return f"{self.agent_name} v{self.version}"
    
    def __repr__(self) -> str:
        """Representação técnica do agente."""
        return f"<{self.__class__.__name__}(name='{self.agent_name}', version='{self.version}')>"


