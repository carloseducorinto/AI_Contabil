# application/state.py
"""
Estado compartilhado para processamento de documentos fiscais.
Implementação com Pydantic v2 + Domain-Driven Design.

Este módulo define todas as estruturas de dados que serão compartilhadas
entre os agentes do sistema LangGraph. Utiliza Pydantic v2 para validação
robusta de dados e type safety.

Principais conceitos implementados:
- Value Objects: Para tipos específicos como CNPJ e Dinheiro
- Entidades de Domínio: Para DocumentoFiscal, DadosParceiro, etc.
- Estado Compartilhado: EstadoProcessamento usado por todos os agentes
- Factory Pattern: Para criação controlada de instâncias
"""

# === IMPORTS PADRÃO PYTHON ===
from datetime import datetime  # Para timestamps e datas de documentos
from decimal import Decimal    # Para valores monetários com precisão exata
from enum import Enum         # Para criar constantes tipadas
from typing import Optional, List, Dict, Any, Union  # Type hints avançados
from uuid import UUID, uuid4  # Para identificadores únicos

# === IMPORTS PYDANTIC V2 ===
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_serializer, ValidationInfo
# BaseModel: Classe base para modelos com validação automática
# Field: Para definir metadados e validações de campos
# ConfigDict: Configurações do modelo (imutabilidade, validação, etc.)
# field_validator: Decorador para validações customizadas
# model_serializer: Serialização customizada para Pydantic v2
# ValidationInfo: Informações de contexto para validações

from pydantic.types import PositiveFloat, StringConstraints
# PositiveFloat: Tipo que aceita apenas números positivos
# StringConstraints: Para aplicar regex e outras restrições em strings

from typing_extensions import Annotated
# Annotated: Para adicionar metadados aos tipos (Python 3.9+ compatibility)


# === CONSTANTES BRASILEIRAS ===
UFS_VALIDAS_BRASIL = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", 
    "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", 
    "RS", "RO", "RR", "SC", "SP", "SE", "TO"
}
"""Conjunto de UFs (Unidades Federativas) válidas do Brasil"""


def validar_uf_brasileira(uf: str) -> str:
    """
    Valida se a UF fornecida é uma Unidade Federativa válida do Brasil.
    
    Args:
        uf: String com 2 caracteres representando a UF
        
    Returns:
        str: A UF validada em maiúsculo
        
    Raises:
        ValueError: Se a UF não for válida
        
    Exemplo:
        validar_uf_brasileira("sp")  # Retorna "SP"
        validar_uf_brasileira("XX")  # Levanta ValueError
    """
    uf_upper = uf.upper().strip()
    
    if len(uf_upper) != 2:
        raise ValueError("UF deve ter exatamente 2 caracteres")
    
    if not uf_upper.isalpha():
        raise ValueError("UF deve conter apenas letras")
    
    if uf_upper not in UFS_VALIDAS_BRASIL:
        ufs_disponiveis = ", ".join(sorted(UFS_VALIDAS_BRASIL))
        raise ValueError(f"UF '{uf_upper}' não é válida. UFs válidas: {ufs_disponiveis}")
    
    return uf_upper


# === ENUMS E CONSTANTES ===
# Os Enums garantem que apenas valores pré-definidos sejam aceitos,
# evitando erros de digitação e padronizando os valores no sistema

class TipoOperacao(str, Enum):
    """
    Define se é uma operação de entrada ou saída para a empresa.
    
    ENTRADA: Compras, aquisições, recebimentos (NFe de fornecedor)
    SAIDA: Vendas, prestações de serviço, transferências (NFe emitida)
    
    Herda de str para ser serializável em JSON automaticamente.
    """
    ENTRADA = "entrada"
    SAIDA = "saida"


class TipoParceiro(str, Enum):
    """
    Classifica o tipo de relacionamento comercial com o parceiro.
    
    CLIENTE: Apenas compra de nós (emitimos NFe para ele)
    FORNECEDOR: Apenas vendemos para nós (recebemos NFe dele)
    AMBOS: Relacionamento bidirecional (compra e vende)
    
    Usado para aplicar regras fiscais específicas por tipo.
    """
    CLIENTE = "cliente"
    FORNECEDOR = "fornecedor"
    AMBOS = "ambos"


class RegimeTributario(str, Enum):
    """
    Regime tributário do parceiro para aplicação de regras fiscais.
    
    LUCRO_REAL: Tributação sobre lucro real (empresas grandes)
    LUCRO_PRESUMIDO: Tributação sobre lucro presumido (empresas médias)
    SIMPLES_NACIONAL: Regime simplificado (empresas pequenas)
    
    Cada regime tem regras diferentes para ICMS, PIS/COFINS, etc.
    """
    LUCRO_REAL = "lucro_real"
    LUCRO_PRESUMIDO = "lucro_presumido"
    SIMPLES_NACIONAL = "simples_nacional"


class StatusProcessamento(str, Enum):
    """
    Controla o estado atual do processamento do documento.
    
    PENDENTE: Aguardando início do processamento
    EM_PROCESSAMENTO: Sendo processado por algum agente
    CONCLUIDO: Processamento finalizado com sucesso
    ERRO: Falha durante o processamento
    REQUER_REVISAO: Baixa confiança, precisa revisão manual
    
    Usado para controle de fluxo e auditoria do processo.
    """
    PENDENTE = "pendente"
    EM_PROCESSAMENTO = "em_processamento"
    CONCLUIDO = "concluido"
    ERRO = "erro"
    REQUER_REVISAO = "requer_revisao"


# === VALUE OBJECTS ===
# Value Objects são objetos que representam valores específicos do domínio
# com suas próprias regras de validação e comportamento. São imutáveis
# e sua identidade é baseada no valor, não na referência.

class CNPJ(BaseModel):
    """
    Value Object para CNPJ brasileiro com validação automática.
    
    Garante que o CNPJ tenha exatamente 14 dígitos numéricos.
    Fornece formatação automática no padrão XX.XXX.XXX/XXXX-XX.
    
    Exemplo de uso:
        cnpj = CNPJ(valor="12345678000190")
        print(cnpj)  # Output: 12.345.678/0001-90
    
    Validações aplicadas:
    - Deve ter exatamente 14 dígitos
    - Deve conter apenas números
    """
    valor: Annotated[str, StringConstraints(pattern=r'^\d{14}$')]
    
    def __str__(self) -> str:
        """Formata o CNPJ no padrão brasileiro XX.XXX.XXX/XXXX-XX"""
        return f"{self.valor[:2]}.{self.valor[2:5]}.{self.valor[5:8]}/{self.valor[8:12]}-{self.valor[12:]}"


class Dinheiro(BaseModel):
    """
    Value Object para valores monetários com precisão decimal.
    
    Usa Decimal em vez de float para evitar erros de arredondamento
    típicos em cálculos financeiros. Garante valores sempre positivos.
    
    Exemplo de uso:
        valor = Dinheiro(valor=Decimal("1250.75"))
        print(valor.valor)  # Output: 1250.75 (sem erros de precisão)
    
    Validações aplicadas:
    - Valor deve ser positivo (>= 0)
    - Usa Decimal para precisão exata
    - Moeda padrão é BRL (Real brasileiro)
    """
    valor: Decimal  # Decimal evita problemas de precisão com float
    moeda: str = Field(default="BRL", description="Código da moeda (ISO 4217)")
    
    @field_validator('valor')
    @classmethod
    def valor_positivo(cls, v):
        """Valida que o valor monetário seja positivo ou zero"""
        if v < 0:
            raise ValueError('Valor deve ser positivo')
        return v


# === ENTIDADES DE DOMÍNIO ===
# Entidades são objetos que possuem identidade própria e representam
# conceitos importantes do domínio de negócio. Diferente dos Value Objects,
# as entidades podem ter estado mutável e são identificadas por um ID.

class ItemDocumentoFiscal(BaseModel):
    """
    Representa um item individual dentro de um documento fiscal (NFe).
    
    Cada linha de produto/serviço em uma NFe é representada por esta entidade.
    Contém informações fiscais essenciais como NCM, CFOP e valores.
    
    Exemplo de uso:
        item = ItemDocumentoFiscal(
            descricao="Notebook Gamer",
            ncm="84713012",  # NCM para computadores portáteis
            cfop="5102",     # Venda no estado
            quantidade=2.0,
            valor_unitario=Dinheiro(valor=Decimal("2500.00")),
            valor_total=Dinheiro(valor=Decimal("5000.00"))
        )
    
    Configurações do modelo:
    - validate_assignment=True: Valida também em atribuições após criação
    - str_strip_whitespace=True: Remove espaços em branco automático
    - frozen=True: Torna o objeto imutável após criação
    """
    model_config = ConfigDict(
        validate_assignment=True,  # Valida sempre que um campo for alterado
        str_strip_whitespace=True,  # Remove espaços extras automaticamente
        frozen=True  # Immutable - não pode ser alterado após criação
    )
    
    codigo_produto: Optional[str] = None  # Código interno da empresa (opcional)
    descricao: str  # Descrição obrigatória do produto/serviço
    ncm: Annotated[str, StringConstraints(pattern=r'^\d{8}$')]  # NCM deve ter 8 dígitos
    cfop: Annotated[str, StringConstraints(pattern=r'^\d{4}$')]  # CFOP deve ter 4 dígitos
    quantidade: PositiveFloat  # Quantidade sempre positiva
    valor_unitario: Dinheiro  # Valor por unidade
    valor_total: Dinheiro  # Valor total do item
    
    @field_validator('valor_total')
    @classmethod
    def validar_valor_total(cls, v, info):
        """
        Validação cruzada: Verifica se valor_total = quantidade × valor_unitario
        
        Aceita diferenças de até 1 centavo devido a arredondamentos.
        Esta validação garante consistência matemática nos dados fiscais.
        """
        if info.data.get('quantidade') and info.data.get('valor_unitario'):
            # Converte quantidade para Decimal para evitar erro de tipo
            quantidade_decimal = Decimal(str(info.data['quantidade']))
            expected = quantidade_decimal * info.data['valor_unitario'].valor
            if abs(v.valor - expected) > Decimal('0.01'):
                raise ValueError('Valor total não confere com quantidade × valor unitário')
        return v


class DocumentoFiscal(BaseModel):
    """
    Entidade principal que representa um documento fiscal completo (NFe).
    
    Agrega todas as informações extraídas do XML da NFe, incluindo:
    - Dados do cabeçalho (número, série, datas)
    - Informações das partes (emitente e destinatário)
    - Lista de itens comercializados
    - Metadados para rastreabilidade
    
    Exemplo de uso:
        doc = DocumentoFiscal(
            numero_nfe="123456789",
            serie="1",
            cnpj_emitente=CNPJ(valor="12345678000190"),
            cnpj_destinatario=CNPJ(valor="98765432000123"),
            data_emissao=datetime.now(),
            valor_total=Dinheiro(valor=Decimal("1500.00")),
            tipo_operacao=TipoOperacao.SAIDA,
            uf_emitente="SP",
            uf_destinatario="RJ",
            itens=[item1, item2],
            hash_xml="abc123..."
        )
    
    Validações aplicadas:
    - NFe deve ter 1-9 dígitos
    - Série deve ter 1-3 dígitos
    - UFs devem ser códigos válidos (2 letras maiúsculas)
    - Deve ter pelo menos 1 item
    """
    model_config = ConfigDict(
        validate_assignment=True,   # Revalida quando campos são alterados
        str_strip_whitespace=True   # Remove espaços extras automaticamente
    )
    
    # === IDENTIFICAÇÃO ÚNICA ===
    id_processamento: UUID = Field(default_factory=uuid4, description="ID único para este processamento")
    
    # === DADOS DO CABEÇALHO DA NFE ===
    numero_nfe: str = Field(min_length=1, max_length=9, description="Número da NFe (1-9 dígitos)")
    serie: str = Field(min_length=1, max_length=3, description="Série da NFe (1-3 dígitos)")
    data_emissao: datetime  # Data/hora de emissão da NFe
    
    # === PARTES ENVOLVIDAS ===
    cnpj_emitente: CNPJ  # Quem emitiu a NFe
    cnpj_destinatario: CNPJ  # Para quem foi emitida a NFe
    
    # === LOCALIZAÇÃO E FISCAL ===
    uf_emitente: str = Field(description="UF do emitente (ex: 'SP')")        # UF do emitente
    uf_destinatario: str = Field(description="UF do destinatário (ex: 'RJ')")  # UF do destinatário
    tipo_operacao: TipoOperacao  # Se é entrada ou saída para nossa empresa
    
    # === VALORES E ITENS ===
    valor_total: Dinheiro  # Valor total da NFe
    itens: List[ItemDocumentoFiscal] = Field(min_length=1, description="Lista de itens (min. 1 item)")
    
    # === METADADOS PARA AUDITORIA ===
    criado_em: datetime = Field(default_factory=datetime.utcnow, description="Timestamp de criação do objeto")
    hash_xml: str = Field(description="Hash SHA-256 do XML original para integridade")
    
    @field_validator('uf_emitente', 'uf_destinatario')
    @classmethod
    def validar_ufs(cls, v: str) -> str:
        """
        Valida se as UFs são válidas no Brasil.
        
        Aplica a validação customizada para garantir que apenas UFs brasileiras
        válidas sejam aceitas, rejeitando códigos como 'XX', 'ZZ', etc.
        """
        return validar_uf_brasileira(v)


class DadosParceiro(BaseModel):
    """
    Dados fiscais e cadastrais de um parceiro comercial (cliente/fornecedor).
    
    Contém todas as informações necessárias para aplicar regras fiscais
    específicas nas operações com este parceiro. Os dados são baseados
    no cadastro da Receita Federal e consultas aos órgãos competentes.
    
    Exemplo de uso:
        parceiro = DadosParceiro(
            cnpj=CNPJ(valor="12345678000190"),
            razao_social="TECH SOLUTIONS LTDA",
            tipo_parceiro=TipoParceiro.CLIENTE,
            regime_tributario=RegimeTributario.SIMPLES_NACIONAL,
            contribuinte_icms=True,
            uf_estabelecimento="SP",
            cnae_principal="6201501",  # Desenvolvimento de software
            optante_simples=True,
            mei=False,
            ultima_atualizacao=datetime.now()
        )
    
    O objeto é imutável (frozen=True) para garantir consistência,
    já que representa um "snapshot" dos dados fiscais em um momento específico.
    """
    model_config = ConfigDict(frozen=True)  # Immutable - dados fiscais não mudam durante processamento
    
    # === IDENTIFICAÇÃO ===
    cnpj: CNPJ  # CNPJ validado do parceiro
    razao_social: str = Field(min_length=1, max_length=255, description="Nome empresarial oficial")
    
    # === CLASSIFICAÇÃO COMERCIAL ===
    tipo_parceiro: TipoParceiro  # Cliente, fornecedor ou ambos
    
    # === DADOS FISCAIS PRINCIPAIS ===
    regime_tributario: RegimeTributario  # Regime para aplicar regras específicas
    contribuinte_icms: bool  # Se é contribuinte do ICMS (afeta alíquotas)
    uf_estabelecimento: str = Field(description="UF da sede (ex: 'SP')")  # UF da sede
    cnae_principal: Annotated[str, StringConstraints(pattern=r'^\d{7}$')]  # Atividade principal (7 dígitos)
    
    # === REGIMES ESPECIAIS ===
    optante_simples: bool  # Se optou pelo Simples Nacional
    mei: bool  # Se é Microempreendedor Individual
    
    # === METADADOS DE CACHE ===
    ultima_atualizacao: datetime  # Quando os dados foram atualizados pela última vez
    situacao_ativa: bool = True  # Se a empresa está ativa na Receita Federal
    
    @field_validator('uf_estabelecimento')
    @classmethod
    def validar_uf_estabelecimento(cls, v: str) -> str:
        """Valida se a UF do estabelecimento é válida no Brasil."""
        return validar_uf_brasileira(v)


class ClassificacaoFiscal(BaseModel):
    """
    Resultado da classificação fiscal aplicada pelo ClassificadorContabilAgent.
    
    Contém todos os códigos e classificações fiscais determinados automaticamente
    pelo agente, baseado nas regras de negócio e tabelas de referência.
    
    Esta classe representa a "decisão fiscal" tomada pelo sistema para o documento,
    incluindo rastreabilidade completa de como a decisão foi tomada.
    
    Exemplo de uso:
        classificacao = ClassificacaoFiscal(
            cfop_aplicado="5102",  # Venda no estado
            ncm_aplicado="84713012",  # NCM específico do produto
            uf_origem="SP",
            uf_destino="RJ",
            regime_tributario_aplicado=RegimeTributario.LUCRO_REAL,
            tipo_operacao_classificada=TipoOperacao.SAIDA,
            observacoes_fiscais="Aplicada regra para equipamentos de informática",
            regras_aplicadas=["REGRA_001", "REGRA_EQUIPAMENTOS_TI"],
            fonte_dados="cfop_ncm_mapping.csv"
        )
    """
    # === CÓDIGOS FISCAIS APLICADOS ===
    cfop_aplicado: Annotated[str, StringConstraints(pattern=r'^\d{4}$')]  # CFOP determinado (4 dígitos)
    ncm_aplicado: Annotated[str, StringConstraints(pattern=r'^\d{8}$')]   # NCM validado (8 dígitos)
    
    # === LOCALIZAÇÃO FISCAL ===
    uf_origem: str = Field(description="UF de origem da operação (ex: 'SP')")   # UF de origem da operação
    uf_destino: str = Field(description="UF de destino da operação (ex: 'RJ')")  # UF de destino da operação
    
    # === CONTEXTO TRIBUTÁRIO ===
    regime_tributario_aplicado: RegimeTributario  # Regime considerado na classificação
    tipo_operacao_classificada: TipoOperacao      # Entrada ou saída determinada
    observacoes_fiscais: Optional[str] = None     # Observações específicas da classificação
    
    # === AUDITORIA E RASTREABILIDADE ===
    regras_aplicadas: List[str] = Field(description="Lista de regras que resultaram nesta classificação")
    fonte_dados: str = Field(description="Base de dados utilizada (ex: cfop_ncm_mapping.csv)")
    
    @field_validator('uf_origem', 'uf_destino')
    @classmethod
    def validar_ufs_fiscais(cls, v: str) -> str:
        """Valida se as UFs de origem e destino são válidas no Brasil."""
        return validar_uf_brasileira(v)


class ContasContabeis(BaseModel):
    """
    Contas contábeis determinadas para o lançamento fiscal.
    
    Define as contas de débito e crédito que devem ser utilizadas
    no lançamento contábil, seguindo o plano de contas da empresa.
    
    O padrão de numeração segue: X.X.XX.XX.XXX
    Exemplo: 1.1.02.01.001 (Ativo Circulante > Caixa e Equivalentes > Caixa > Conta Principal)
    
    Exemplo de uso:
        contas = ContasContabeis(
            conta_debito="1.1.02.01.001",    # Clientes a Receber
            conta_credito="4.1.01.01.001",   # Receita de Vendas
            descricao_debito="Clientes Diversos",
            descricao_credito="Vendas de Produtos",
            centro_custo="CC001",
            natureza_debito="Devedora",
            natureza_credito="Credora"
        )
    """
    # === CONTAS CONTÁBEIS (PADRÃO BRASILEIRO) ===
    conta_debito: Annotated[str, StringConstraints(pattern=r'^\d{1,2}\.\d{1,2}\.\d{2}\.\d{2}\.\d{3}$')]  # Formato: X.X.XX.XX.XXX
    conta_credito: Annotated[str, StringConstraints(pattern=r'^\d{1,2}\.\d{1,2}\.\d{2}\.\d{2}\.\d{3}$')] # Formato: X.X.XX.XX.XXX
    
    # === DESCRIÇÕES DAS CONTAS ===
    descricao_debito: str   # Nome/descrição da conta de débito
    descricao_credito: str  # Nome/descrição da conta de crédito
    
    # === CONTROLE GERENCIAL ===
    centro_custo: Optional[str] = None  # Centro de custo para controle gerencial (opcional)
    
    # === VALIDAÇÃO CONTÁBIL ===
    # Natureza das contas para validar se o lançamento está correto
    natureza_debito: str = Field(description="Natureza da conta: 'Devedora' ou 'Credora'")
    natureza_credito: str = Field(description="Natureza da conta: 'Devedora' ou 'Credora'")


class MetricasQualidade(BaseModel):
    """
    Métricas de qualidade e confiança do processamento automático.
    
    Sistema de scoring para avaliar a qualidade da classificação automática
    e determinar se é necessária revisão manual. Cada score varia de 0.0 a 1.0.
    
    Critérios de qualidade:
    - score_confianca: Score geral (média ponderada dos outros scores)
    - score_dados_entrada: Qualidade dos dados de entrada (completude, consistência)
    - score_mapeamento: Precisão do mapeamento CFOP/NCM encontrado
    - score_validacao: Sucesso nas validações cruzadas
    
    Exemplo de uso:
        metricas = MetricasQualidade(
            score_confianca=0.95,
            score_dados_entrada=0.98,  # Dados muito completos
            score_mapeamento=0.92,     # Mapeamento encontrado com alta precisão
            score_validacao=0.96,      # Validações passaram
            requer_revisao_manual=False,  # Score alto, sem necessidade de revisão
            dados_incompletos=False,
            regras_aplicadas_com_sucesso=True,
            validacao_cruzada_ok=True
        )
    """
    # === SCORES DE QUALIDADE (0.0 a 1.0) ===
    score_confianca: float = Field(ge=0.0, le=1.0, description="Score geral de confiança")
    score_dados_entrada: float = Field(ge=0.0, le=1.0, description="Qualidade dos dados de entrada")
    score_mapeamento: float = Field(ge=0.0, le=1.0, description="Precisão do mapeamento fiscal")
    score_validacao: float = Field(ge=0.0, le=1.0, description="Sucesso nas validações")
    
    # === CONTROLE DE REVISÃO ===
    requer_revisao_manual: bool  # Se precisa de intervenção humana
    motivo_baixa_confianca: Optional[str] = None  # Razão específica para baixa confiança
    
    # === FLAGS DE QUALIDADE ===
    dados_incompletos: bool = False           # Se faltaram dados importantes
    regras_aplicadas_com_sucesso: bool = True # Se as regras fiscais foram aplicadas corretamente
    validacao_cruzada_ok: bool = True         # Se as validações cruzadas passaram


class MetadadosProcessamento(BaseModel):
    """
    Metadados completos para observabilidade e auditoria do processamento.
    
    Registra todas as informações necessárias para rastrear, debugar e auditar
    o processamento de documentos fiscais. Essencial para troubleshooting
    e análise de performance.
    
    Exemplo de uso:
        metadados = MetadadosProcessamento(
            timestamp_inicio=datetime.utcnow(),
            versao_agente="1.2.0",
            ambiente="production",
            bases_consultadas=["cfop_ncm_mapping.csv", "parametros_parceiro.csv"],
            cache_utilizado=True
        )
    """
    # === IDENTIFICAÇÃO ÚNICA ===
    id_execucao: UUID = Field(default_factory=uuid4, description="ID único desta execução")
    
    # === TIMING E PERFORMANCE ===
    timestamp_inicio: datetime  # Quando o processamento começou
    timestamp_fim: Optional[datetime] = None  # Quando terminou (preenchido ao finalizar)
    tempo_processamento_ms: Optional[int] = None  # Duração total em milissegundos
    
    # === VERSIONAMENTO ===
    versao_agente: str = Field(default="1.0.0", description="Versão do agente que processou")
    versao_schema: str = Field(default="1.0.0", description="Versão do schema de dados")
    ambiente: str = Field(default="production", description="Ambiente onde está rodando")
    
    # === DADOS E CACHE ===
    bases_consultadas: List[str] = Field(default_factory=list, description="Bases de dados utilizadas")
    cache_utilizado: bool = False  # Se dados em cache foram utilizados
    
    # === OBSERVABILIDADE (DISTRIBUTED TRACING) ===
    trace_id: UUID = Field(default_factory=uuid4, description="ID para rastreamento distribuído")
    span_id: str = Field(default_factory=lambda: str(uuid4())[:8], description="ID do span atual")


# === ESTADO PRINCIPAL ===
class EstadoProcessamento(BaseModel):
    """
    Estado compartilhado principal usado por todos os agentes LangGraph.
    
    Esta é a estrutura central que circula entre todos os agentes do sistema,
    sendo progressivamente enriquecida com informações conforme passa por
    cada etapa do processamento.
    
    Fluxo típico:
    1. Criado com XML bruto e dados básicos
    2. ClassificadorContabilAgent adiciona classificacao_fiscal e contas_contabeis
    3. RetencaoTributariaAgent adiciona retencoes_tributarias
    4. Outros agentes adicionam suas respectivas informações
    5. Estado final contém todas as informações processadas
    
    Exemplo de uso inicial:
        estado = EstadoProcessamento(
            documento_xml_raw="<xml>...</xml>",
            status=StatusProcessamento.PENDENTE
        )
    
    Exemplo após processamento completo:
        # Estado final terá todos os campos preenchidos pelos respectivos agentes
        assert estado.classificacao_fiscal is not None
        assert estado.contas_contabeis is not None
        assert estado.metricas_qualidade.score_confianca > 0.8
    
    Características importantes:
    - Validação automática com Pydantic v2
    - Serialização JSON configurada
    - Metadados de auditoria automáticos
    - Compatível com LangGraph TypedDict pattern
    """
    model_config = ConfigDict(
        validate_assignment=True,  # Revalida campos sempre que alterados
        use_enum_values=True       # Serializa enums como valores string
    )
    
    # === IDENTIFICAÇÃO E CONTROLE ===
    id_processamento: UUID = Field(default_factory=uuid4, description="ID único do processamento")
    status: StatusProcessamento = StatusProcessamento.PENDENTE  # Estado atual do processamento
    
    # === DADOS DE ENTRADA (INPUT) ===
    documento_xml_raw: Optional[str] = Field(None, description="XML bruto da NFe recebido")
    documento_fiscal: Optional[DocumentoFiscal] = None    # Dados extraídos e validados do XML
    dados_parceiro: Optional[DadosParceiro] = None        # Informações fiscais do parceiro
    
    # === SAÍDAS DO CLASSIFICADOR CONTÁBIL ===
    classificacao_fiscal: Optional[ClassificacaoFiscal] = None  # CFOP, NCM, UFs determinados
    contas_contabeis: Optional[ContasContabeis] = None          # Contas de débito/crédito
    
    # === CONTROLE DE QUALIDADE ===
    metricas_qualidade: Optional[MetricasQualidade] = None  # Scores de confiança e flags
    
    # === METADADOS E AUDITORIA ===
    metadados_processamento: MetadadosProcessamento = Field(
        default_factory=lambda: MetadadosProcessamento(
            timestamp_inicio=datetime.utcnow()
        ),
        description="Metadados de execução e observabilidade"
    )
    historico_agentes: List[str] = Field(
        default_factory=list,
        description="Lista de agentes que processaram este estado"
    )
    
    # === CAMPOS PARA PRÓXIMOS AGENTES ===
    # Estes campos serão preenchidos pelos respectivos agentes especializados
    retencoes_tributarias: Optional[Dict[str, Any]] = None    # RetencaoTributariaAgent
    validacao_setorial: Optional[Dict[str, Any]] = None       # EspecialistaSetorialAgent
    sugestao_ml: Optional[Dict[str, Any]] = None              # AprendizagemContabilAgent
    validacao_plano_contas: Optional[Dict[str, Any]] = None   # ValidadorContabilAgent
    periodo_competencia: Optional[Dict[str, Any]] = None      # GestorCompetenciaAgent
    conciliacao_bancaria: Optional[Dict[str, Any]] = None     # ConciliadorBancarioAgent
    
    @model_serializer
    def serialize_model(self):
        """
        Serialização customizada para Pydantic v2 - substitui json_encoders deprecated.
        
        Converte tipos especiais (datetime, Decimal, UUID) para formatos JSON-compatíveis
        mantendo precisão e legibilidade.
        """
        data = {}
        
        for field_name, field_value in self.__dict__.items():
            if isinstance(field_value, datetime):
                # Converte datetime para formato ISO
                data[field_name] = field_value.isoformat()
            elif isinstance(field_value, Decimal):
                # Converte Decimal para string mantendo precisão
                data[field_name] = str(field_value)
            elif isinstance(field_value, UUID):
                # Converte UUID para string
                data[field_name] = str(field_value)
            else:
                # Mantém outros tipos como estão
                data[field_name] = field_value
        
        return data
    
    def marcar_processamento_concluido(self) -> None:
        """
        Marca o processamento como concluído e calcula métricas de tempo.
        
        Atualiza o status para CONCLUIDO, registra o timestamp final
        e calcula automaticamente o tempo total de processamento.
        
        Deve ser chamado pelo último agente da cadeia de processamento.
        """
        self.status = StatusProcessamento.CONCLUIDO
        self.metadados_processamento.timestamp_fim = datetime.utcnow()
        
        # Calcula tempo total de processamento se temos o início
        if self.metadados_processamento.timestamp_inicio:
            delta = self.metadados_processamento.timestamp_fim - self.metadados_processamento.timestamp_inicio
            self.metadados_processamento.tempo_processamento_ms = int(delta.total_seconds() * 1000)
    
    def adicionar_agente_ao_historico(self, nome_agente: str) -> None:
        """
        Adiciona um agente ao histórico de processamento com timestamp.
        
        Registra qual agente processou este estado e quando,
        criando uma trilha de auditoria completa.
        
        Args:
            nome_agente: Nome do agente (ex: "ClassificadorContabilAgent")
        
        Exemplo:
            estado.adicionar_agente_ao_historico("ClassificadorContabilAgent")
            # Resultado: ["ClassificadorContabilAgent:2025-01-08T19:45:23.123456"]
        """
        timestamp = datetime.utcnow().isoformat()
        entrada_historico = f"{nome_agente}:{timestamp}"
        self.historico_agentes.append(entrada_historico)


# === FACTORY E BUILDERS ===
class EstadoProcessamentoFactory:
    """
    Factory para criação controlada de instâncias de EstadoProcessamento.
    
    Centraliza a criação de estados para diferentes cenários de uso,
    garantindo configuração correta e consistente dos objetos.
    
    Padrão Factory é usado para:
    - Encapsular lógica de criação complexa
    - Garantir configuração correta
    - Facilitar testes com diferentes cenários
    - Manter flexibilidade para futuras mudanças
    """
    
    @staticmethod
    def criar_para_nfe(xml_raw: str, cnpj_parceiro: str = None) -> EstadoProcessamento:
        """
        Cria estado inicial para processamento de uma NFe.
        
        Este é o ponto de entrada principal do sistema quando uma nova
        NFe chega para processamento. Cria o estado com os dados mínimos
        necessários para iniciar a cadeia de agentes.
        
        Args:
            xml_raw: XML completo da NFe a ser processada
            cnpj_parceiro: CNPJ do parceiro (opcional, pode ser extraído do XML)
            
        Returns:
            EstadoProcessamento configurado para início de processamento
            
        Exemplo:
            xml_nfe = "<NFe>...</NFe>"
            estado = EstadoProcessamentoFactory.criar_para_nfe(xml_nfe)
            assert estado.status == StatusProcessamento.PENDENTE
            assert estado.documento_xml_raw == xml_nfe
        """
        return EstadoProcessamento(
            documento_xml_raw=xml_raw,
            status=StatusProcessamento.PENDENTE
        )