# application/workflow.py - VERSÃO LANGGRAPH
"""
Workflow LangGraph para Agentes Contábeis.
Implementação estado-da-arte usando grafos direcionados para coordenação de agentes.

Este módulo utiliza LangGraph para criar um pipeline robusto e visualmente
inspecionável de agentes contábeis, com suporte a execução condicional,
checkpoints e recuperação de falhas.

Características profissionais:
- Grafo direcionado com nós condicionais
- Checkpoints para recuperação de falhas  
- Execução paralela quando apropriado
- Visualização do grafo de execução
- Integração nativa com agentes existentes
- Observabilidade completa do fluxo
"""

# === IMPORTS PADRÃO PYTHON ===
import logging
from typing import Dict, List, Optional, TypedDict, Annotated, Any
from datetime import datetime

# === IMPORTS LANGGRAPH ===
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.message import add_messages

# === IMPORTS DO PROJETO ===
from agents.base_agent import BaseAgent, AgentError
from agents.xml_parser_agent import XmlParserAgent
from agents.dados_parceiro_agent import DadosParceiroAgent
from agents.classificador_contabil import ClassificadorContabilAgent
from application.state import EstadoProcessamento, StatusProcessamento


# === ESTADO LANGGRAPH ===
class ValidationState(TypedDict):
    """
    Estado compartilhado no grafo LangGraph para agentes contábeis.
    
    Compatível com o EstadoProcessamento existente, servindo como
    wrapper para integração com LangGraph enquanto mantém toda
    a funcionalidade e validação do Pydantic.
    
    Características profissionais:
    - Compatibilidade total com EstadoProcessamento
    - Serialização automática para checkpoints
    - Typing forte para verificação estática
    - Extensibilidade para novos campos
    """
    # Estado principal encapsulado
    estado_processamento: EstadoProcessamento
    
    # Controle de fluxo LangGraph
    proximo_agente: Optional[str]
    agentes_executados: List[str]
    erro_pipeline: Optional[str]
    
    # Métricas de execução
    tempo_inicio_pipeline: datetime
    checkpoint_ativo: bool


# === AGENTES LANGGRAPH ===
class LangGraphAgentWrapper:
    """
    Wrapper profissional para integrar agentes BaseAgent com LangGraph.
    
    Responsabilidades:
    - Adaptar interface BaseAgent para nós LangGraph
    - Gerenciar transições de estado consistentes
    - Aplicar políticas de erro padronizadas
    - Coletar métricas específicas do LangGraph
    - Manter observabilidade completa
    """
    
    def __init__(self, agent_class: type[BaseAgent], agent_name: str):
        self.agent_class = agent_class
        self.agent_name = agent_name
        self.logger = logging.getLogger(f"langgraph.{agent_name}")
    
    def execute(self, state: ValidationState) -> ValidationState:
        """
        Executa agente e retorna estado atualizado compatível com LangGraph.
        
        Args:
            state: Estado atual do pipeline
            
        Returns:
            Estado atualizado após execução do agente
        """
        try:
            # Inicializa agente
            agent = self.agent_class()
            
            self.logger.info(
                f"Executando {self.agent_name}",
                extra={
                    "trace_id": str(state["estado_processamento"].metadados_processamento.trace_id),
                    "agent_version": agent.version
                }
            )
            
            # Executa agente sobre o estado e captura o estado atualizado
            estado_atualizado = agent.execute(state["estado_processamento"])
            
            # Atualiza o estado no ValidationState com o estado retornado pelo agente
            state["estado_processamento"] = estado_atualizado
            
            # Atualiza controle de fluxo
            state["agentes_executados"].append(self.agent_name)
            state["estado_processamento"].historico_agentes.append(self.agent_name)
            
            self.logger.info(f"{self.agent_name} executado com sucesso")
            
            return state
            
        except Exception as e:
            error_msg = f"Erro em {self.agent_name}: {str(e)}"
            
            self.logger.error(
                error_msg,
                extra={"agent_name": self.agent_name},
                exc_info=True
            )
            
            # Define erro no pipeline  
            state["erro_pipeline"] = error_msg
            state["estado_processamento"].status = StatusProcessamento.ERRO
            
            return state


# === NODOS DO GRAFO ===
def xml_parser_node(state: ValidationState) -> ValidationState:
    """Nó para parsing de XML da NFe."""
    wrapper = LangGraphAgentWrapper(XmlParserAgent, "XmlParserAgent")
    return wrapper.execute(state)


def dados_parceiro_node(state: ValidationState) -> ValidationState:
    """Nó para carregamento de dados do parceiro comercial."""
    wrapper = LangGraphAgentWrapper(DadosParceiroAgent, "DadosParceiroAgent")
    return wrapper.execute(state)


def classificador_contabil_node(state: ValidationState) -> ValidationState:
    """Nó para classificação fiscal contábil."""
    wrapper = LangGraphAgentWrapper(ClassificadorContabilAgent, "ClassificadorContabilAgent") 
    return wrapper.execute(state)


# === CONDICIONAIS DE ROTEAMENTO ===
def should_continue_from_xml_parser(state: ValidationState) -> str:
    """Determina próximo nó após XML Parser."""
    if state.get("erro_pipeline"):
        return "handle_error"
    
    estado = state["estado_processamento"]
    
    # Se XML foi processado, vai para DadosParceiro
    if estado.documento_fiscal:
        return "dados_parceiro"
    else:
        return END


def should_continue_from_dados_parceiro(state: ValidationState) -> str:
    """Determina próximo nó após DadosParceiro."""
    if state.get("erro_pipeline"):
        return "handle_error"
    
    estado = state["estado_processamento"]
    
    # Debug: verificar se dados do parceiro foram carregados
    logger = logging.getLogger("langgraph.routing")
    logger.info(f"Verificando roteamento após DadosParceiro: dados_parceiro={'PRESENTE' if estado.dados_parceiro else 'AUSENTE'}")
    
    # Se dados do parceiro foram carregados, vai para Classificação
    if estado.dados_parceiro:
        logger.info("✅ Direcionando para ClassificadorContabilAgent")
        return "classificador_contabil"
    else:
        logger.warning("❌ Dados do parceiro ausentes - terminando pipeline")
        return END


def should_continue_from_classificador(state: ValidationState) -> str:
    """Determina próximo nó após Classificador."""
    if state.get("erro_pipeline"):
        return "handle_error"
    
    # Sempre termina após classificação
    return END


def handle_error_node(state: ValidationState) -> ValidationState:
    """Nó para tratamento centralizado de erros."""
    estado = state["estado_processamento"]
    estado.status = StatusProcessamento.ERRO
    
    # Log estruturado do erro
    logging.getLogger("langgraph.error_handler").error(
        "Pipeline encerrado por erro",
        extra={
            "trace_id": str(estado.metadados_processamento.trace_id),
            "erro": state.get("erro_pipeline"),
            "agentes_executados": state.get("agentes_executados", [])
        }
    )
    
    return state


# === CONSTRUTOR DO GRAFO ===
class ContabilWorkflowGraph:
    """
    Construtor profissional do grafo LangGraph para processamento contábil.
    
    Características estado-da-arte:
    - Grafo direcionado com lógica condicional
    - Checkpoints automáticos para recuperação
    - Observabilidade completa com logging estruturado
    - Extensibilidade para novos agentes
    - Visualização do grafo de execução
    - Métricas detalhadas de performance
    """
    
    def __init__(self):
        self.logger = logging.getLogger("langgraph.ContabilWorkflowGraph")
        self.checkpointer = MemorySaver()  # Para checkpoints em memória
    
    def build_graph(self) -> StateGraph:
        """
        Constrói o grafo de processamento contábil.
        
        Returns:
            Grafo LangGraph configurado e compilado
        """
        # Inicializa construtor do grafo
        workflow = StateGraph(ValidationState)
        
        # === ADICIONA NÓS ===
        workflow.add_node("xml_parser", xml_parser_node)
        workflow.add_node("dados_parceiro", dados_parceiro_node)
        workflow.add_node("classificador_contabil", classificador_contabil_node)
        workflow.add_node("handle_error", handle_error_node)
        
        # === DEFINE PONTO DE ENTRADA ===
        workflow.set_entry_point("xml_parser")
        
        # === ADICIONA ARESTAS CONDICIONAIS ===
        workflow.add_conditional_edges(
            "xml_parser",
            should_continue_from_xml_parser,
            {
                "dados_parceiro": "dados_parceiro",
                "handle_error": "handle_error",
                END: END
            }
        )
        
        workflow.add_conditional_edges(
            "dados_parceiro",
            should_continue_from_dados_parceiro,
            {
                "classificador_contabil": "classificador_contabil",
                "handle_error": "handle_error",
                END: END
            }
        )
        
        workflow.add_conditional_edges(
            "classificador_contabil", 
            should_continue_from_classificador,
            {
                "handle_error": "handle_error",
                END: END
            }
        )
        
        # === ARESTAS DE ERRO ===
        workflow.add_edge("handle_error", END)
        
        # Compila grafo com checkpointer
        compiled_graph = workflow.compile(checkpointer=self.checkpointer)
        
        self.logger.info("Grafo LangGraph compilado com sucesso")
        
        return compiled_graph
    
    def create_initial_state(self, xml_content: str) -> ValidationState:
        """
        Cria estado inicial para execução do grafo.
        
        Args:
            xml_content: XML da NFe para processamento
            
        Returns:
            Estado inicial compatível com LangGraph
        """
        from application.state import EstadoProcessamentoFactory
        
        # Cria estado base  
        estado = EstadoProcessamentoFactory.criar_para_nfe(xml_content)
        
        # Wrapper LangGraph
        initial_state: ValidationState = {
            "estado_processamento": estado,
            "proximo_agente": "xml_parser", 
            "agentes_executados": [],
            "erro_pipeline": None,
            "tempo_inicio_pipeline": datetime.utcnow(),
            "checkpoint_ativo": True
        }
        
        return initial_state


# === INTERFACE PRINCIPAL ===
class LangGraphContabilPipeline:
    """
    Interface principal para execução do pipeline contábil com LangGraph.
    
    Fornece API simples e profissional para processamento de NFe,
    ocultando complexidade do grafo e fornecendo funcionalidades
    avançadas como checkpoints e observabilidade.
    """
    
    def __init__(self):
        self.graph_builder = ContabilWorkflowGraph()
        self.compiled_graph = self.graph_builder.build_graph()
        self.logger = logging.getLogger("langgraph.ContabilPipeline")
    
    def process_nfe(self, xml_content: str, thread_id: str = "default") -> EstadoProcessamento:
        """
        Processa NFe através do pipeline LangGraph.
        
        Args:
            xml_content: XML da NFe
            thread_id: ID único para checkpointing
            
        Returns:
            Estado final processado
            
        Raises:
            Exception: Se pipeline falhar
        """
        # Cria estado inicial
        initial_state = self.graph_builder.create_initial_state(xml_content)
        
        execution_id = str(initial_state["estado_processamento"].metadados_processamento.trace_id)
        
        self.logger.info(
            "Iniciando pipeline LangGraph",
            extra={
                "execution_id": execution_id,
                "thread_id": thread_id
            }
        )
        
        try:
            # Executa grafo com configuração
            config = {"configurable": {"thread_id": thread_id}}
            
            # Streaming execution para observabilidade
            final_state = None
            for step in self.compiled_graph.stream(initial_state, config):
                self.logger.debug(
                    "Executando passo do grafo",
                    extra={
                        "execution_id": execution_id,
                        "step": str(step)
                    }
                )
                final_state = step
            
            # Extrai estado final
            if final_state:
                # O stream retorna dict com chave sendo o último nó executado
                last_node_output = list(final_state.values())[0]
                resultado_final = last_node_output["estado_processamento"]
            else:
                raise Exception("Grafo não retornou estado final")
            
            # Verifica se houve erro
            if last_node_output.get("erro_pipeline"):
                raise Exception(f"Pipeline falhou: {last_node_output['erro_pipeline']}")
            
            # Finaliza estado
            resultado_final.status = StatusProcessamento.CONCLUIDO
            resultado_final.metadados_processamento.timestamp_fim = datetime.utcnow()
            
            self.logger.info(
                "Pipeline LangGraph concluído com sucesso",
                extra={
                    "execution_id": execution_id,
                    "agentes_executados": last_node_output.get("agentes_executados", [])
                }
            )
            
            return resultado_final
            
        except Exception as e:
            self.logger.error(
                f"Pipeline LangGraph falhou: {str(e)}", 
                extra={"execution_id": execution_id},
                exc_info=True
            )
            raise
    
    def get_graph_visualization(self) -> str:
        """
        Retorna representação visual do grafo em formato Mermaid.
        
        Returns:
            str: Diagrama Mermaid do grafo ou mensagem de erro
        """
        try:
            # Tenta gerar visualização Mermaid
            mermaid_diagram = self.compiled_graph.get_graph().draw_mermaid()
            
            # Verifica se já tem cabeçalho de configuração
            if mermaid_diagram.startswith("---"):
                # Já tem configuração, usa como está
                formatted_diagram = mermaid_diagram
            else:
                # Adiciona cabeçalho para melhor formatação
                formatted_diagram = f"""---
config:
  flowchart:
    curve: linear
    padding: 20
---
{mermaid_diagram}"""
            
            self.logger.debug("Visualização Mermaid gerada com sucesso")
            return formatted_diagram
            
        except Exception as e:
            error_msg = f"Erro ao gerar visualização Mermaid: {str(e)}"
            self.logger.warning(error_msg)
            
            # Fallback: Descrição textual do grafo
            return self._generate_text_visualization()
    
    def _generate_text_visualization(self) -> str:
        """Gera visualização textual simples do grafo."""
        return """
🔄 FLUXO DO PIPELINE LANGGRAPH:

1. 📥 ENTRADA
   └── xml_parser (XmlParserAgent)
       
2. 👥 DADOS PARCEIRO  
   └── dados_parceiro (DadosParceiroAgent)
   
3. 🏷️ CLASSIFICAÇÃO
   └── classificador_contabil (ClassificadorContabilAgent)
   
4. ❌ TRATAMENTO DE ERRO
   └── handle_error (ErrorHandler)
   
5. 📤 SAÍDA
   └── END

🔀 ROTEAMENTO CONDICIONAL:
• XML Parser → Dados Parceiro (se documento_fiscal presente)
• Dados Parceiro → Classificador (se dados_parceiro presente)  
• Qualquer erro → Handle Error
• Classificador concluído → END
"""
    
    def render_graph_diagram(self) -> None:
        """
        Renderiza o diagrama do grafo visualmente (se em ambiente compatível).
        
        Para ambientes Jupyter, tenta renderizar usando IPython.display.
        Para outros ambientes, exibe versão textual no terminal.
        """
        # Verifica se está em ambiente Jupyter
        if self._is_jupyter_environment():
            self._render_jupyter_diagram()
        else:
            # Ambiente terminal - exibe versão textual
            print(self.get_graph_visualization())
    
    def _is_jupyter_environment(self) -> bool:
        """Detecta se está executando em ambiente Jupyter."""
        try:
            # Verifica se IPython está disponível (dependência opcional)
            __import__('IPython')
            # Verifica se get_ipython() retorna uma instância válida  
            ipython_module = __import__('IPython')  # type: ignore # Dependência opcional
            get_ipython = getattr(ipython_module, 'get_ipython', None)
            return get_ipython() is not None if get_ipython else False
        except (ImportError, AttributeError):
            return False
    
    def _render_jupyter_diagram(self) -> None:
        """Renderiza diagrama em ambiente Jupyter."""
        try:
            # Import dinâmico para evitar warning do linter
            IPython = __import__('IPython')  # type: ignore # Dependência opcional
            display = IPython.display
            
            mermaid_code = self.get_graph_visualization()
            display.display(display.HTML(f"""
            <script src="https://cdn.jsdelivr.net/npm/mermaid/dist/mermaid.min.js"></script>
            <div class="mermaid">
            {mermaid_code}
            </div>
            <script>
            mermaid.initialize({{startOnLoad:true}});
            </script>
            """))
        except Exception as e:
            self.logger.warning(f"Erro ao renderizar diagrama Jupyter: {e}")
            print(self.get_graph_visualization())


# === FUNÇÕES DE CONVENIÊNCIA ===
def process_nfe_langgraph(xml_content: str) -> EstadoProcessamento:
    """
    Função de conveniência para processar NFe com LangGraph.
    
    Args:
        xml_content: XML da NFe
        
    Returns:
        Estado final processado
    """
    pipeline = LangGraphContabilPipeline()
    return pipeline.process_nfe(xml_content)


def create_contabil_pipeline() -> LangGraphContabilPipeline:
    """Cria instância do pipeline contábil LangGraph."""
    return LangGraphContabilPipeline()