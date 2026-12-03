"""
===============================================================================
 JEDILANG - compilador de uma linguagem de programação temática de Star Wars
===============================================================================

Trabalho da disciplina de Compiladores. Este arquivo contém o compilador
COMPLETO da JediLang, em Python puro (só biblioteca padrão): lê um arquivo de
código-fonte, analisa, gera código intermediário e executa o programa.

-------------------------------------------------------------------------------
 1. O QUE É A JEDILANG
-------------------------------------------------------------------------------
Uma linguagem imperativa pequena, com TIPAGEM ESTÁTICA e INFERÊNCIA DE TIPOS,
em que as palavras-chave são expressões do universo Star Wars. Ela tem:
  - variáveis cujo tipo é inferido do valor inicial e não muda mais
    (FORCE_FLOW x = 10;  ->  x é KYBER_CRYSTAL para sempre);
  - funções com parâmetros tipados e tipo de retorno opcional (COUNCIL_ORDER);
  - if/else (TRUST_THE_FORCE / FEEL_THE_DARK_SIDE) e for (TRAINING_ROUTINE);
  - saída na tela com TRANSMIT_HOLO, que imprime um "holograma";
  - comentários de linha  // ...   e de bloco  /* ... */ ;
  - todo comando simples termina em ';' e todo bloco fica entre { e }.

Palavras-chave (o dicionário original está em pergaminho_do_jedi.txt):

  JediLang            Python   C / Java        Observação
  ------------------  -------  --------------  -------------------------------
  FORCE_FLOW          (nada)   int x = ...;    declara variável (tipo inferido)
  COUNCIL_ORDER       def      tipo f(...)     declara função
  BECOME_ONE          return   return          devolve o valor da função
  TRUST_THE_FORCE     if       if              condicional
  FEEL_THE_DARK_SIDE  else     else            senão
  TRAINING_ROUTINE    for      for             laço (início; condição; passo)
  TRANSMIT_HOLO       print    printf          saída na tela
  LIGHTSABER_DUEL     while    while           reservada: o parser ainda não aceita
  COMM_RECEIVE        input    scanf           reservada: o parser ainda não aceita
  HOLOCRON            class    struct          reservada: o parser ainda não aceita
  STRONGER_THAN       >        >               relacional
  WEAKER_THAN         <        <               relacional
  EQUALS_THE_BALANCE  ==       ==              relacional
  DISCORD             !=       !=              relacional
  ALLIANCE  (ou AND)  and      &&              lógico
  DIVIDED   (ou OR)   or       ||              lógico
  LIGHT               True     true            valor DESTINY
  DARK                False    false           valor DESTINY
  THE_VOID            None     void            "sem valor"
  + - * /             + - * /  + - * /         '/' é sempre divisão real

Tipos:

  JediLang       Interno  Python  C       Exemplo de valor
  -------------  -------  ------  ------  ------------------------------------
  KYBER_CRYSTAL  int      int     int     42
  BALANCE        float    float   double  2.5  (dígitos dos dois lados do ponto)
  PROPHECY       string   str     char*   "Yoda"  (sem quebra de linha/escapes)
  DESTINY        bool     bool    bool    LIGHT ou DARK
  THE_VOID       void     None    void    retorno de função que não devolve nada

  A única conversão implícita é KYBER_CRYSTAL -> BALANCE (alargamento, não perde
  nada). BALANCE -> KYBER_CRYSTAL é erro, porque perderia a parte decimal.

Exemplo de programa:

  /* Fatorial na JediLang */
  COUNCIL_ORDER KYBER_CRYSTAL fatorial(KYBER_CRYSTAL n) {
      TRUST_THE_FORCE (n WEAKER_THAN 2) {
          BECOME_ONE 1;
      }
      BECOME_ONE n * fatorial(n - 1);          // recursão
  }

  FORCE_FLOW resultado = fatorial(5);          // tipo inferido: KYBER_CRYSTAL
  TRUST_THE_FORCE (resultado STRONGER_THAN 100) {
      TRANSMIT_HOLO("Mestre " + "Jedi");       // PROPHECY + PROPHECY = concatenação
  } FEEL_THE_DARK_SIDE {
      TRANSMIT_HOLO(resultado);
  }
  TRAINING_ROUTINE (FORCE_FLOW i = 0; i WEAKER_THAN 3; i = i + 1) {
      TRANSMIT_HOLO(i * 1.5);                  // KYBER_CRYSTAL * BALANCE -> BALANCE
  }

  Saída da execução:
      📡 [HOLOGRAMA]: Mestre Jedi
      📡 [HOLOGRAMA]: 0.0
      📡 [HOLOGRAMA]: 1.5
      📡 [HOLOGRAMA]: 3.0

-------------------------------------------------------------------------------
 2. AS 5 FASES DO COMPILADOR E O FLUXO DE DADOS
-------------------------------------------------------------------------------
  código-fonte (texto)
      |  fase 1 - LÉXICO: tokenize()                                  [seção 1]
      v
  lista de Token(tipo, lexema, linha, coluna)  +  "lacunas" (onde houve erro léxico)
      |  fase 2 - SINTÁTICO: ParserJedilang.parse()  (LL(1), modo pânico)   [seção 2]
      v
  AST: dicionários aninhados {"TipoNodo": ..., "Linha": ..., "Coluna": ...}
      |  fase 3 - SEMÂNTICO: AnalisadorSemantico.analisar()                [seção 3]
      |           (só roda se as fases 1 e 2 terminarem sem erros)
      v
  AST DECORADA (+ "TipoInferido", "Coercoes", "Assinatura")  +  TabelaSimbolos
      |  fase 4 - CÓDIGO INTERMEDIÁRIO: GeradorTAC.gerar()                 [seção 4]
      |           (só roda se não houver nenhum erro)
      v
  TAC: lista de InstrucaoTAC, impressa como  "t1 = a + b",  "ifFalse t1 goto .L1"...
      |  fase 4.1 - CÓDIGO FINAL: GeradorMIPS.gerar()                     [seção 4.1]
      |           (só roda se não houver nenhum erro)
      v
  ASSEMBLY MIPS: impresso e salvo em <arquivo>.asm, roda no simulador MARS

  AST DECORADA
      |  fase 5 - EXECUÇÃO: InterpretadorJedilang.executar()               [seção 5]
      |           (só roda se não houver nenhum erro)
      v
  📡 [HOLOGRAMA]: ...      (o interpretador percorre a AST; quem consome o TAC é o
                            GeradorMIPS, e o assembly dele imprime a mesma coisa no MARS)

  Todas as fases registram erros e avisos num único RelatorioDiagnosticos [seção 0],
  com linha e coluna, para mostrar todos os problemas de uma vez. A seção 6 é o
  "main": encadeia as fases e decide quais podem rodar.

-------------------------------------------------------------------------------
 3. COMO RODAR
-------------------------------------------------------------------------------
  python Jedilang/Jedilang.py                                   # compila Jedilang/codigo.txt
  python Jedilang/Jedilang.py Jedilang/testes/tac_expressoes.txt

  O caminho é procurado a partir da pasta atual e, se não existir, a partir da
  pasta deste arquivo. A saída vem nesta ordem: contagem de tokens, diagnósticos,
  TAC, assembly MIPS, execução, AST (JSON) e tabela de símbolos. O processo termina com código
  0 se não houve erros e 1 se houve (avisos não contam).

-------------------------------------------------------------------------------
 4. ORGANIZAÇÃO DESTE ARQUIVO
-------------------------------------------------------------------------------
  0. Diagnósticos ........ Diagnostico, ErroCompilacao, RelatorioDiagnosticos
  1. Léxico .............. tokens, Token, PADRAO_SCANNER, tokenize()
  2. Sintático ........... ParserJedilang (um método parse_* por regra da gramática)
  3. Semântico ........... Simbolo, Escopo, TabelaSimbolos, VisitanteAST, AnalisadorSemantico
  4. Código intermediário  InstrucaoTAC, formatar_tac(), GeradorTAC
  4.1 Código final (MIPS)  GeradorMIPS
  5. Interpretador ....... RetornoFuncao, InterpretadorJedilang
  6. Execução principal .. lê o arquivo e encadeia as fases
"""

import re
import json
import os
import sys
from collections import namedtuple

# Saída sempre em UTF-8 (acentos e emojis corretos no painel do VS Code / Code Runner)
sys.stdout.reconfigure(encoding="utf-8")

# =============================================================================
# --- 0. DIAGNÓSTICOS (Erros e avisos com linha e coluna) ---
# =============================================================================
#
# Infraestrutura compartilhada por TODAS as fases (léxica, sintática e semântica).
# Em vez de cada fase dar print() ou parar no primeiro problema, todas registram aqui
# seus erros/avisos. No final, o relatório imprime tudo ordenado por posição.
# Isso permite:
#   - mostrar vários erros de uma vez (o usuário corrige tudo numa rodada só);
#   - diferenciar ERRO (bloqueia a execução) de AVISO (só alerta, ex.: variável não usada);
#   - decidir, no main, se o semântico e o interpretador devem rodar (total_erros() == 0).
#
# Entrada : chamadas erro()/aviso() vindas de cada fase (ou uma ErroCompilacao do parser).
# Saída   : o bloco "--- Diagnósticos: N erro(s), M aviso(s) ---", com o trecho do código
#           e um '^' embaixo da coluna exata do problema.
# Decisões de projeto:
#   - diagnósticos idênticos (mesma mensagem no mesmo ponto) são guardados uma vez só;
#   - a impressão é ordenada por (linha, coluna), e não pela fase que achou o problema,
#     para o relatório ser lido de cima para baixo junto com o código;
#   - o parser não chama erro() diretamente: ele LANÇA ErroCompilacao, que interrompe o
#     comando atual; quem captura (parse_StatementList) registra e se recupera.

# Um diagnóstico = severidade ("ERRO"/"AVISO"), fase ("Léxico"/"Sintático"/"Semântico"),
# mensagem e posição no código-fonte.
Diagnostico = namedtuple("Diagnostico", ["severidade", "fase", "mensagem", "linha", "coluna"])


class ErroCompilacao(Exception):
    """Exceção lançada pelo parser para abandonar o comando atual (recuperação em modo pânico).

    O parser não tenta "consertar" o comando com erro: ele lança esta exceção, que sobe
    até parse_StatementList. Lá o erro é registrado no relatório e o parser pula tokens
    até um ponto seguro (sincronizar) para continuar analisando o resto do arquivo.

    Atributos:
        fase (str): fase que detectou o erro (o parser usa "Sintático").
        mensagem (str): texto do erro mostrado ao usuário.
        linha, coluna (int | None): posição do erro no código-fonte.
        indice_token (int | None): posição na lista de tokens onde o parser falhou.
            Serve para comparar com as "lacunas" do léxico e não reportar um erro
            sintático que é só consequência de um erro léxico.
    """

    def __init__(self, fase, mensagem, linha=None, coluna=None, indice_token=None):
        """Guarda os dados do erro.

        Parâmetros:
            fase (str): "Sintático" (é o único uso hoje).
            mensagem (str): descrição do problema, ex.: "Esperava ';', encontrou 'FORCE_FLOW'".
            linha (int | None): linha do erro (começa em 1).
            coluna (int | None): coluna do erro (começa em 1).
            indice_token (int | None): índice do token atual do parser no momento do erro.
        """
        super().__init__(mensagem)
        self.fase = fase
        self.mensagem = mensagem
        self.linha = linha
        self.coluna = coluna
        self.indice_token = indice_token  # posição na lista de tokens onde o parser falhou


class RelatorioDiagnosticos:
    """Acumula erros e avisos de todas as fases para a compilação não parar na primeira falha.

    Um único objeto desta classe é criado no main e passado para o léxico, o parser e o
    analisador semântico. No fim, imprimir() mostra tudo, e total_erros() decide se as
    fases seguintes (semântico, TAC, interpretador) podem rodar.

    Atributos:
        linhas_fonte (list[str]): o código-fonte quebrado em linhas, para imprimir o trecho
            de cada problema com o '^' embaixo.
        itens (list[Diagnostico]): os diagnósticos na ordem em que foram registrados.
        _vistos (set[Diagnostico]): conjunto usado para descartar diagnósticos repetidos.
    """

    def __init__(self, codigo_fonte):
        """Cria um relatório vazio.

        Parâmetros:
            codigo_fonte (str): o texto completo do programa JediLang sendo compilado.
        """
        self.linhas_fonte = codigo_fonte.splitlines()
        self.itens = []
        self._vistos = set()

    def _adicionar(self, severidade, fase, mensagem, linha, coluna):
        """Registra um diagnóstico, ignorando duplicatas exatas.

        Parâmetros:
            severidade (str): "ERRO" ou "AVISO".
            fase (str): "Léxico", "Sintático" ou "Semântico".
            mensagem (str): texto mostrado ao usuário.
            linha, coluna (int | None): posição no código (None = fim do arquivo/sem posição).
        """
        diagnostico = Diagnostico(severidade, fase, mensagem, linha, coluna)
        if diagnostico in self._vistos:  # mesma mensagem no mesmo ponto: não repete
            return
        self._vistos.add(diagnostico)
        self.itens.append(diagnostico)

    def erro(self, fase, mensagem, linha=None, coluna=None):
        """Registra um ERRO (bloqueia o semântico, o TAC e a execução, conforme a fase).

        Parâmetros:
            fase (str): fase que encontrou o problema, ex.: "Léxico".
            mensagem (str): descrição, ex.: "Símbolo desconhecido '$' (perturbação na Força)."
            linha, coluna (int | None): posição do problema (começam em 1).
        """
        self._adicionar("ERRO", fase, mensagem, linha, coluna)

    def aviso(self, fase, mensagem, linha=None, coluna=None):
        """Registra um AVISO: algo suspeito que NÃO impede a compilação nem a execução.

        Exemplos: variável nunca lida, shadowing, código inalcançável.

        Parâmetros:
            fase (str): fase que encontrou o problema (hoje só o "Semântico" gera avisos).
            mensagem (str): descrição do aviso.
            linha, coluna (int | None): posição do problema.
        """
        self._adicionar("AVISO", fase, mensagem, linha, coluna)

    def registrar(self, excecao):
        """Registra como ERRO uma ErroCompilacao capturada pelo parser.

        Parâmetros:
            excecao (ErroCompilacao): exceção com fase, mensagem, linha e coluna.
        """
        self.erro(excecao.fase, excecao.mensagem, excecao.linha, excecao.coluna)

    def total_erros(self):
        """Retorna (int) quantos diagnósticos são ERRO. Zero = o programa pode seguir adiante."""
        return sum(1 for d in self.itens if d.severidade == "ERRO")

    def total_avisos(self):
        """Retorna (int) quantos diagnósticos são AVISO."""
        return sum(1 for d in self.itens if d.severidade == "AVISO")

    def imprimir(self):
        """Imprime o cabeçalho com os totais e cada diagnóstico, ordenados por linha e coluna.

        Formato de cada item:
            [ERRO SEMÂNTICO] linha 9, coluna 15: Variável 'poder' não declarada.
                 9 | TRANSMIT_HOLO(poder);
                   |               ^
        """
        print(f"\n--- Diagnósticos: {self.total_erros()} erro(s), {self.total_avisos()} aviso(s) ---")
        # Diagnóstico sem linha (fim do arquivo) recebe 10**9 para ir para o final da lista
        for d in sorted(self.itens, key=lambda d: (d.linha or 10**9, d.coluna or 0)):
            local = f"linha {d.linha}, coluna {d.coluna}" if d.linha else "fim do arquivo"
            print(f"[{d.severidade} {d.fase.upper()}] {local}: {d.mensagem}")
            # Mostra a linha do código com um '^' embaixo da coluna do problema
            if d.linha and d.linha <= len(self.linhas_fonte):
                trecho = self.linhas_fonte[d.linha - 1].replace("\t", " ")
                print(f"  {d.linha:>4} | {trecho}")
                print(f"       | {' ' * (d.coluna - 1)}^")


# =============================================================================
# --- 1. ANALISADOR LÉXICO (O Dicionário) ---
# =============================================================================
#
# Papel: transformar o texto do programa (uma sequência de caracteres) numa sequência
# de TOKENS, as "palavras" da linguagem, cada uma com sua categoria e posição.
#
#     FORCE_FLOW d = (a + b) * c;
#     -> TOKEN_CHAVE 'FORCE_FLOW' (1,1), TOKEN_IDENTIFIER 'd' (1,12), TOKEN_ASSIGN '=' (1,14),
#        TOKEN_SIMBOLO '(' (1,16), TOKEN_IDENTIFIER 'a' (1,17), TOKEN_OP_MATH '+' (1,19), ...
#
# Entrada : o código-fonte (str).
# Saída   : (lista de Token, conjunto de "lacunas"); erros léxicos vão para o relatório.
#
# Decisões de projeto:
#   - Duas etapas. (1) Um ÚNICO regex (PADRAO_SCANNER) varre o texto e corta em pedaços:
#     espaço, comentário, string, separador ou "palavra". (2) Cada separador/palavra é
#     CLASSIFICADO pelo dicionário 'tokens', testando as categorias em ordem com fullmatch.
#   - A ordem do dicionário importa: palavras-chave vêm antes de TOKEN_IDENTIFIER (senão
#     FORCE_FLOW viraria identificador) e FLOAT antes de INT. Como é fullmatch, um nome
#     como 'FEEL_THE_DARK_SIDEcl' não casa com a palavra-chave e vira identificador.
#   - O scanner roda sobre o texto original, sem pré-processamento: assim cada token
#     sabe sua linha e coluna exatas, que as outras fases usam nas mensagens de erro.
#   - Recuperação de erros: símbolo desconhecido e string sem fechar são reportados e
#     DESCARTADOS, e a análise continua. O índice onde algo foi descartado vira uma
#     "lacuna", para o parser não reportar um segundo erro que é só consequência deste.
#   - Comentários e espaços não viram tokens, mas suas quebras de linha são contadas.

# Dicionário de categorias: nome do token -> regex que o lexema inteiro precisa casar.
#   TOKEN_CHAVE        palavras-chave de comando (algumas só reservadas, ver cabeçalho)
#   TOKEN_TIPO_VALOR   tipos (KYBER_CRYSTAL...) e valores literais especiais (LIGHT, DARK, THE_VOID)
#   TOKEN_OP_LOGICO    operadores relacionais e lógicos escritos por extenso
#   TOKEN_OP_MATH      + - * /
#   TOKEN_FLOAT_LITERAL / TOKEN_INT_LITERAL   números (float exige dígitos dos dois lados: 2.5)
#   TOKEN_IDENTIFIER   nomes de variáveis e funções: letra ou '_' seguido de letras/dígitos/'_'
#   TOKEN_ASSIGN / TOKEN_SIMBOLO              '=' e a pontuação ( ) { } ; ,
# Repare que '>' '<' '!' não existem: comparações usam palavras (STRONGER_THAN...).
# Também não há menos unário: '-1' gera erro sintático (use 0 - 1).
tokens = {
    "TOKEN_CHAVE": r"HOLOCRON|FORCE_FLOW|COUNCIL_ORDER|TRUST_THE_FORCE|FEEL_THE_DARK_SIDE|LIGHTSABER_DUEL|TRAINING_ROUTINE|TRANSMIT_HOLO|COMM_RECEIVE|BECOME_ONE",
    "TOKEN_TIPO_VALOR": r"KYBER_CRYSTAL|PROPHECY|BALANCE|DESTINY|LIGHT|DARK|THE_VOID",
    # Sobra de uma versão anterior: o parser não usa mais este token (os parâmetros usam
    # TOKEN_TIPO_VALOR). Efeito colateral: 'string', 'int' e 'float' viram palavras reservadas.
    "TOKEN_TIPO_DADO": r"string|int|float",
    "TOKEN_OP_LOGICO": r"STRONGER_THAN|WEAKER_THAN|EQUALS_THE_BALANCE|DISCORD|ALLIANCE|DIVIDED|AND|OR",
    "TOKEN_OP_MATH": r"[+\-*/]",
    "TOKEN_FLOAT_LITERAL": r"\d+\.\d+",
    "TOKEN_INT_LITERAL": r"\d+",
    "TOKEN_IDENTIFIER": r"[a-zA-Z_][a-zA-Z0-9_]*",
    "TOKEN_ASSIGN": r"=",
    "TOKEN_SIMBOLO": r"[(){};,]",
}

# Um token: 'tipo' é a categoria (ex.: "TOKEN_IDENTIFIER"), 'lexema' é o texto exato
# encontrado no código (ex.: "aura") e 'linha'/'coluna' dão a posição (começando em 1).
# Adicionado para o semântico: o parser copia essa posição para os nodos da AST, e assim
# o analisador semântico consegue apontar o lugar exato de cada erro.
Token = namedtuple("Token", ["tipo", "lexema", "linha", "coluna"])

# Scanner único sobre o código original (sem pré-processar), para não perder linha/coluna.
# Cada grupo nomeado é uma categoria; m.lastgroup diz qual casou:
#   ESPACO / COMENTARIO_*  -> ignorados (só servem para contar quebras de linha)
#   COMENTARIO_ABERTO      -> '/*' sem '*/': erro léxico
#   STRING / STRING_ABERTA -> string normal ou string sem aspas de fechamento (erro)
#   SEPARADOR / PALAVRA    -> classificados depois pelo dicionário 'tokens'
PADRAO_SCANNER = re.compile(r'''
    (?P<ESPACO>\s+)
  | (?P<COMENTARIO_BLOCO>/\*.*?\*/)
  | (?P<COMENTARIO_ABERTO>/\*)
  | (?P<COMENTARIO_LINHA>//[^\n]*)
  | (?P<STRING>"[^"\n]*")
  | (?P<STRING_ABERTA>"[^"\n]*)
  | (?P<SEPARADOR>[=(){};+\-*/,])
  | (?P<PALAVRA>[^\s=(){};+\-*/,"]+)
''', re.VERBOSE | re.DOTALL)

def tokenize(codigo, diagnosticos):
    """Fase 1 (léxico): transforma o código-fonte em uma lista de tokens com linha e coluna.

    Percorre o texto com PADRAO_SCANNER. Espaços e comentários são pulados; strings viram
    TOKEN_STRING_LITERAL; separadores e palavras são classificados pelo dicionário 'tokens'.
    O que não se encaixa em nenhuma categoria é um erro léxico: é reportado e descartado
    (recuperação léxica), e a análise continua.

    Parâmetros:
        codigo (str): o texto completo do programa JediLang.
        diagnosticos (RelatorioDiagnosticos): onde os erros léxicos são registrados.

    Retorna:
        tuple[list[Token], set[int]]: (tokens, lacunas). As 'lacunas' dizem ao parser onde o
        léxico descartou algo inválido (índice na lista de tokens), para ele não reportar
        um erro sintático que é só consequência do erro léxico.

    Também imprime a linha "Tokens encontrados: N | Erros lexicos: M".

    Exemplo:
        FORCE_FLOW c = 3 $ 4;
        -> tokens: FORCE_FLOW, c, =, 3, 4, ;   ('$' foi descartado)
        -> lacunas: {4}   (o '$' estaria entre o '3' (índice 3) e o '4' (índice 4))
        -> erro: "Símbolo desconhecido '$' (perturbação na Força)." na linha 1, coluna 18
    """
    resultado = []
    erros = 0
    linha, inicio_linha = 1, 0  # inicio_linha = índice do 1º caractere da linha atual (para calcular a coluna)
    lacunas = set()  # índices na lista de tokens onde algo inválido foi descartado

    for m in PADRAO_SCANNER.finditer(codigo):
        # m.lastgroup = nome do grupo do regex que casou (ESPACO, STRING, PALAVRA...)
        categoria, lexema = m.lastgroup, m.group()
        coluna = m.start() - inicio_linha + 1

        if categoria == "STRING":
            resultado.append(Token("TOKEN_STRING_LITERAL", lexema, linha, coluna))

        elif categoria in ("SEPARADOR", "PALAVRA"):
            # Testa as categorias na ordem do dicionário; a primeira que casar o lexema
            # INTEIRO vence. Se nenhuma casar, fica o tipo de "perturbação" (erro léxico).
            tipo_encontrado = "TOKEN_DISTURBANCE_IN_THE_FORCE"
            for tipo, padrao in tokens.items():
                if re.fullmatch(padrao, lexema):
                    tipo_encontrado = tipo
                    break

            if tipo_encontrado == "TOKEN_DISTURBANCE_IN_THE_FORCE":
                # Recuperação léxica: reporta e descarta o token inválido
                erros = erros + 1
                lacunas.add(len(resultado))
                diagnosticos.erro("Léxico", f"Símbolo desconhecido '{lexema}' (perturbação na Força).", linha, coluna)
            else:
                resultado.append(Token(tipo_encontrado, lexema, linha, coluna))

        elif categoria == "STRING_ABERTA":
            erros = erros + 1
            lacunas.add(len(resultado))
            diagnosticos.erro("Léxico", "String não fechada: faltou '\"' antes do fim da linha.", linha, coluna)

        elif categoria == "COMENTARIO_ABERTO":
            erros = erros + 1
            lacunas.add(len(resultado))
            diagnosticos.erro("Léxico", "Comentário de bloco '/*' nunca é fechado com '*/'.", linha, coluna)
            # Sem '*/', todo o resto do arquivo faz parte do comentário: não há mais tokens
            break

        # Atualiza linha/coluna: espaços, comentários de bloco e strings podem conter quebras
        # de linha. A nova linha começa logo depois do último '\n' deste lexema.
        quebras = lexema.count("\n")
        if quebras:
            linha += quebras
            inicio_linha = m.start() + lexema.rfind("\n") + 1

    print(f"Tokens encontrados: {len(resultado)} | Erros lexicos: {erros}")
    return resultado, lacunas


# =============================================================================
# --- 2. ANALISADOR SINTÁTICO (A Gramática LL(1)) ---
# =============================================================================
#
# Papel: verificar se a sequência de tokens segue a GRAMÁTICA da JediLang e montar a
# AST (Árvore Sintática Abstrata), a estrutura que as fases seguintes percorrem.
#
# Entrada : lista de Token + lacunas do léxico.
# Saída   : AST como dicionários aninhados; erros sintáticos vão para o relatório.
#
# Gramática (EBNF: { } = repete 0 ou mais vezes, [ ] = opcional, | = alternativa).
# Cada regra é implementada por um método parse_<Regra>:
#
#   Programa      -> StatementList EOF
#   StatementList -> { Statement }                         (para em '}' ou EOF)
#   Statement     -> VarDecl | FunctionDecl | IfStmt | ForStmt | FuncCall | ReturnStmt
#                  | UserFuncCall ';' | Assignment ';'
#   VarDecl       -> FORCE_FLOW ID '=' Expr ';'
#   Assignment    -> ID '=' Expr
#   FunctionDecl  -> COUNCIL_ORDER [TIPO] ID '(' [Parametro { ',' Parametro }] ')' Block
#   Parametro     -> TIPO ID
#   Block         -> '{' StatementList '}'
#   IfStmt        -> TRUST_THE_FORCE '(' Expr ')' Block [FEEL_THE_DARK_SIDE Block]
#   ForStmt       -> TRAINING_ROUTINE '(' VarDecl Expr ';' Assignment ')' Block
#   FuncCall      -> TRANSMIT_HOLO '(' Expr ')' ';'
#   ReturnStmt    -> BECOME_ONE Expr ';'
#   UserFuncCall  -> ID '(' [Expr { ',' Expr }] ')'
#   Expr          -> RelExpr  { (ALLIANCE | DIVIDED | AND | OR) RelExpr }
#   RelExpr       -> MathExpr { (STRONGER_THAN | WEAKER_THAN | EQUALS_THE_BALANCE | DISCORD) MathExpr }
#   MathExpr      -> Term     { ('+' | '-') Term }
#   Term          -> Primary  { ('*' | '/') Primary }
#   Primary       -> UserFuncCall | ID | INT | FLOAT | STRING | TIPO_VALOR | '(' Expr ')'
#
#   (TIPO e TIPO_VALOR = qualquer TOKEN_TIPO_VALOR; quem rejeita "LIGHT" como tipo ou
#    "KYBER_CRYSTAL" como valor é o semântico.)
#
# Precedência, da MENOR para a MAIOR: lógicos (ALLIANCE e DIVIDED no MESMO nível) <
# relacionais < '+' '-' < '*' '/' < parênteses. Quanto mais "funda" a regra, mais forte
# ela prende os operandos: em 'a + b * c' o Term (b * c) é montado antes do '+'.
#
# Decisões de projeto:
#   - DESCIDA RECURSIVA LL(1): lê da esquerda para a direita, constrói a derivação mais à
#     esquerda e escolhe cada regra olhando só o token atual (FORCE_FLOW -> VarDecl,
#     TRUST_THE_FORCE -> IfStmt...). É simples de escrever à mão, um método por regra,
#     e dá mensagens de erro precisas ("Esperava ';'..."), porque o parser sabe sempre o
#     que espera a seguir.
#   - Sem recursão à esquerda: 'MathExpr -> MathExpr + Term' faria o método chamar a si
#     mesmo para sempre. Foi reescrita como 'Term { + Term }' (um laço while), que ainda
#     monta a árvore associativa à esquerda: a - b - c = (a - b) - c.
#   - O único ponto que espia além do token atual é "ID seguido de '('" (chamada) contra
#     "ID seguido de '='" (atribuição). Equivale à gramática FATORADA à esquerda
#     (Statement -> ID Resto; Resto -> '(' Args ')' ';' | '=' Expr ';'), que é LL(1).
#   - RECUPERAÇÃO EM MODO PÂNICO: ao achar um erro, o método lança ErroCompilacao; o
#     parse_StatementList captura, registra e chama sincronizar(), que descarta tokens
#     até um ponto seguro (';', '}' ou o início de um comando). Assim, um único arquivo
#     pode mostrar vários erros sintáticos, sem parar no primeiro.
#   - Cada nodo recebe "Linha"/"Coluna" (via posicao()), usados nas mensagens do semântico.
#
# Formato da AST: cada nodo é um dict com "TipoNodo". Tipos possíveis:
#   Programa, DeclaracaoVariavel, Atribuicao, DeclaracaoFuncao, Retorno, CondicionalIf,
#   LacoFor, ChamadaFuncao (TRANSMIT_HOLO), ChamadaFuncaoUsuario, OperacaoLogica,
#   OperacaoRelacional, OperacaoMatematica, LiteralOuVariavel.
#   Parâmetros de função são dicts simples {"Tipo", "Nome", "Linha", "Coluna"}.
#   Blocos são listas de comandos (não há um nodo "Bloco").

class ParserJedilang:
    """Analisador sintático LL(1) por descida recursiva, com recuperação em modo pânico.

    Cada regra da gramática (ver o bloco acima) é um método parse_<Regra> que consome os
    tokens daquela construção e devolve o nodo da AST correspondente.

    Atributos:
        INICIO_COMANDO (set[str]): palavras que iniciam um comando; são pontos de
            sincronização do modo pânico.
        tokens (list[Token]): tokens produzidos pelo léxico.
        pos (int): índice do token atual (o "cursor" do parser).
        diagnosticos (RelatorioDiagnosticos): onde os erros são registrados.
        lacunas_lexicas (set[int]): índices onde o léxico descartou algo inválido.
        eof (Token): token artificial "EOF" devolvido quando os tokens acabam.

    Uso:
        parser = ParserJedilang(lista_tokens, diagnosticos, lacunas)
        ast = parser.parse()      # {"TipoNodo": "Programa", "Corpo": [...]}
    """

    # Pontos de sincronização do modo pânico: o próximo comando começa em um destes
    INICIO_COMANDO = {"FORCE_FLOW", "COUNCIL_ORDER", "TRUST_THE_FORCE", "TRANSMIT_HOLO", "BECOME_ONE", "TRAINING_ROUTINE"}

    def __init__(self, tokens, diagnosticos, lacunas_lexicas=None):
        """Prepara o parser para ler os tokens a partir do primeiro.

        Parâmetros:
            tokens (list[Token]): saída do tokenize().
            diagnosticos (RelatorioDiagnosticos): relatório compartilhado.
            lacunas_lexicas (set[int] | None): índices de tokens descartados pelo léxico.
        """
        self.tokens = tokens
        self.pos = 0
        self.diagnosticos = diagnosticos
        self.lacunas_lexicas = lacunas_lexicas or set()
        # O EOF fica logo depois do último token, para um erro "encontrou fim do arquivo"
        # apontar para o fim do código, e não para a linha 1
        if tokens:
            ultimo = tokens[-1]
            self.eof = Token("EOF", "", ultimo.linha, ultimo.coluna + len(ultimo.lexema))
        else:
            self.eof = Token("EOF", "", 1, 1)

    def token_atual(self):
        """Retorna (Token) o token na posição atual, ou o token EOF se a lista acabou.

        Nunca avança o cursor: é o "olhar sem consumir" (lookahead de 1 token) do LL(1).
        """
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.eof

    def posicao(self, token=None):
        """Retorna a posição de um token no formato usado pelos nodos da AST.

        Adicionado para o semântico: os métodos parse_* espalham esse dicionário no nodo
        (**pos), e é dali que AnalisadorSemantico.erro() lê a posição.

        Parâmetros:
            token (Token | None): token desejado; se None, usa o token atual.

        Retorna:
            dict: {"Linha": int, "Coluna": int}
        """
        token = token or self.token_atual()
        return {"Linha": token.linha, "Coluna": token.coluna}

    def erro(self, mensagem, linha=None, coluna=None):
        """Lança ErroCompilacao para abandonar o comando atual (não retorna).

        Parâmetros:
            mensagem (str): texto do erro sintático.
            linha, coluna (int | None): posição a reportar; se omitidas, usa a do token atual.

        Lança:
            ErroCompilacao: com fase "Sintático" e o índice do token atual (self.pos).
        """
        token = self.token_atual()
        raise ErroCompilacao("Sintático", mensagem, linha or token.linha, coluna or token.coluna, self.pos)

    def descrever(self, token):
        """Retorna (str) como mostrar o token numa mensagem: o lexema, ou "fim do arquivo" para EOF."""
        return "fim do arquivo" if token.tipo == "EOF" else token.lexema

    def consumir(self, tipo_esperado=None, lexema_esperado=None):
        """Confere o token atual, avança o cursor e devolve o lexema consumido.

        É o "match" clássico do parser LL(1): se o token não for o esperado, é erro sintático.

        Parâmetros:
            tipo_esperado (str | None): categoria exigida, ex.: "TOKEN_IDENTIFIER".
            lexema_esperado (str | None): texto exigido, ex.: ";" ou "FORCE_FLOW".
            Se os dois forem None, consome qualquer token.

        Retorna:
            str: o lexema do token consumido (ex.: o nome da variável).

        Lança:
            ErroCompilacao: "Esperava ';', encontrou 'FORCE_FLOW'" e semelhantes.
        """
        token = self.token_atual()
        tipo, lexema = token.tipo, token.lexema
        if tipo_esperado and tipo != tipo_esperado:
            self.erro(f"Esperava tipo '{tipo_esperado}', encontrou '{tipo}' no lexema '{self.descrever(token)}'")
        if lexema_esperado and lexema != lexema_esperado:
            mensagem = f"Esperava '{lexema_esperado}', encontrou '{self.descrever(token)}'"
            if lexema_esperado == ";" and self.pos > 0:
                # ';' faltando: aponta para o fim do token anterior, não para a próxima linha
                anterior = self.tokens[self.pos - 1]
                self.erro(mensagem, anterior.linha, anterior.coluna + len(anterior.lexema))
            self.erro(mensagem)
        self.pos += 1
        return lexema

    def parse(self):
        """Ponto de entrada do parser. Retorna (dict) a AST completa: o nodo Programa."""
        return self.parse_Programa()

    def parse_Programa(self):
        """Regra: Programa -> StatementList EOF

        Lê todos os comandos do nível global. Se sobrar um '}' sem '{' correspondente
        (StatementList para em '}'), reporta o erro, pula o '}' e continua lendo.

        Retorna:
            dict: {"TipoNodo": "Programa", "Corpo": [comandos...]}
        """
        corpo = self.parse_StatementList()
        # Recuperação: '}' sem '{' correspondente no nível global
        while self.token_atual().tipo != "EOF":
            token = self.token_atual()
            self.diagnosticos.erro("Sintático", "'}' inesperado (não há '{' correspondente).", token.linha, token.coluna)
            self.pos += 1
            corpo.extend(self.parse_StatementList())
        return {"TipoNodo": "Programa", "Corpo": corpo}

    def parse_StatementList(self):
        """Regra: StatementList -> { Statement }     (até encontrar '}' ou EOF)

        É AQUI que mora a recuperação em modo pânico: cada comando é lido dentro de um
        try. Se parse_Statement lançar ErroCompilacao, o erro é registrado (a menos que
        seja consequência de um erro léxico) e sincronizar() pula até um ponto seguro;
        depois o laço segue com o próximo comando.

        Retorna:
            list[dict]: os comandos lidos com sucesso (os com erro ficam de fora).

        Exemplo (testes/sintatico_erros.txt):
            FORCE_FLOW a = 1          <- falta ';': erro, sincroniza no FORCE_FLOW seguinte
            FORCE_FLOW b = ;          <- falta expressão: erro, sincroniza consumindo o ';'
            TRANSMIT_HOLO(a);         <- lido normalmente
        """
        statements = []
        while self.token_atual().tipo != "EOF" and self.token_atual().lexema != "}":
            inicio = self.pos
            try:
                statements.append(self.parse_Statement())
            except ErroCompilacao as erro:
                # --- Modo pânico: registra o erro e continua no próximo comando.
                # Se o parser falhou exatamente onde o léxico descartou um token inválido,
                # o erro sintático é consequência do léxico e não é reportado (evita cascata).
                if erro.indice_token not in self.lacunas_lexicas:
                    self.diagnosticos.registrar(erro)
                self.sincronizar()
                if self.pos == inicio:
                    self.pos += 1  # garante progresso
        return statements

    def sincronizar(self):
        """Modo pânico: descarta tokens até ';' (consumido), '}' ou o início de um novo comando.

        - ';' é consumido, porque marca o fim do comando com erro;
        - '}' NÃO é consumido: ele fecha um bloco e quem tem que lê-lo é o parse_Block;
        - uma palavra de INICIO_COMANDO NÃO é consumida: ela começa o próximo comando,
          que será analisado normalmente.
        """
        while self.token_atual().tipo != "EOF":
            lexema = self.token_atual().lexema
            if lexema == ";":
                self.pos += 1
                return
            if lexema == "}" or lexema in self.INICIO_COMANDO:
                return
            self.pos += 1

    def parse_Statement(self):
        """Regra: Statement -> VarDecl | FunctionDecl | IfStmt | ForStmt | FuncCall | ReturnStmt
                            | UserFuncCall ';' | Assignment ';'

        Escolhe a alternativa olhando só o token atual (LL(1)): cada comando começa com
        uma palavra-chave diferente. O único caso que precisa de mais informação é o
        identificador: 'dobro(2);' é chamada e 'x = 2;' é atribuição, então o parser espia
        o token seguinte ('(' ou não).

        Retorna:
            dict: o nodo do comando (DeclaracaoVariavel, CondicionalIf, Atribuicao...).

        Lança:
            ErroCompilacao: "Comando não reconhecido '...'" (ex.: LIGHTSABER_DUEL, que é
            palavra reservada mas ainda não tem regra na gramática).
        """
        tipo, lexema = self.token_atual().tipo, self.token_atual().lexema

        if lexema == "FORCE_FLOW":
            return self.parse_VarDecl()
        elif lexema == "COUNCIL_ORDER":
            return self.parse_FunctionDecl()
        elif lexema == "TRUST_THE_FORCE":
            return self.parse_IfStmt()
        elif lexema == "TRANSMIT_HOLO":
            return self.parse_FuncCall()
        elif lexema == "BECOME_ONE":
            return self.parse_ReturnStmt()
        elif lexema == "TRAINING_ROUTINE":
            return self.parse_ForStmt()
        elif tipo == "TOKEN_IDENTIFIER":
            # Espia o token depois do identificador (sem consumir) para decidir entre
            # chamada de função e atribuição; equivale à gramática fatorada à esquerda
            prox_lexema = ""
            if self.pos + 1 < len(self.tokens):
                prox_lexema = self.tokens[self.pos + 1].lexema

            if prox_lexema == "(":
                ast = self.parse_UserFuncCall()
                self.consumir(lexema_esperado=";")
                return ast
            else:
                ast = self.parse_Assignment()
                self.consumir(lexema_esperado=";")
                return ast
        else:
            self.erro(f"Comando não reconhecido '{lexema}'")

    def parse_FunctionDecl(self):
        """Regra: FunctionDecl -> COUNCIL_ORDER [TIPO] ID '(' [Parametro { ',' Parametro }] ')' Block

        O tipo de retorno é opcional (ex.: COUNCIL_ORDER KYBER_CRYSTAL soma(...)).
        Se vier, o semântico confere cada BECOME_ONE contra ele. Se não vier (None),
        o semântico infere o tipo a partir do primeiro BECOME_ONE.

        Exemplo:
            COUNCIL_ORDER KYBER_CRYSTAL dobro(KYBER_CRYSTAL n) {
                BECOME_ONE n * 2;
            }

        Retorna:
            dict: {"TipoNodo": "DeclaracaoFuncao", "Nome": "dobro", "TipoRetorno": "KYBER_CRYSTAL" ou None,
                   "Parametros": [{"Tipo", "Nome", "Linha", "Coluna"}, ...], "Bloco": [comandos],
                   "Linha", "Coluna"}   (a posição é a do nome da função)
        """
        self.consumir(lexema_esperado="COUNCIL_ORDER")
        tipo_retorno = None
        if self.token_atual().tipo == "TOKEN_TIPO_VALOR":
            tipo_retorno = self.consumir()
        pos = self.posicao()
        nome_funcao = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(lexema_esperado="(")

        parametros = []
        if self.token_atual().lexema != ")":
            parametros.append(self.parse_Parametro())
            while self.token_atual().lexema == ",":
                self.consumir(lexema_esperado=",")
                parametros.append(self.parse_Parametro())

        self.consumir(lexema_esperado=")")
        bloco = self.parse_Block()
        return {"TipoNodo": "DeclaracaoFuncao", "Nome": nome_funcao, "TipoRetorno": tipo_retorno, "Parametros": parametros, "Bloco": bloco, **pos}

    def parse_Parametro(self):
        """Regra: Parametro -> TIPO ID          (ex.: KYBER_CRYSTAL n)

        O tipo vira o tipo do Simbolo do parâmetro no semântico, que o usa para checar os
        argumentos de cada chamada. O parser aceita qualquer TOKEN_TIPO_VALOR (inclusive
        LIGHT/DARK); quem rejeita "LIGHT flag" é o semântico (resolver_tipo).

        Retorna:
            dict: {"Tipo": "KYBER_CRYSTAL", "Nome": "n", "Linha", "Coluna"} (posição do nome).
        """
        tipo_dado = self.consumir(tipo_esperado="TOKEN_TIPO_VALOR")
        pos = self.posicao()
        nome_param = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        return {"Tipo": tipo_dado, "Nome": nome_param, **pos}

    def parse_UserFuncCall(self):
        """Regra: UserFuncCall -> ID '(' [Expr { ',' Expr }] ')'

        Chamada de função do usuário: nome(arg1, arg2, ...). Usada como comando (parse_Statement,
        que consome o ';' depois) e como expressão (parse_Primary). Gera o nodo
        ChamadaFuncaoUsuario, que o semântico confere contra a assinatura guardada na
        tabela de símbolos. Cada argumento é uma expressão completa, então chamadas podem
        ser aninhadas: soma(x, soma(1, 2)).

        Retorna:
            dict: {"TipoNodo": "ChamadaFuncaoUsuario", "Nome": "soma", "Argumentos": [exprs], "Linha", "Coluna"}
        """
        pos = self.posicao()
        nome_funcao = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(lexema_esperado="(")

        argumentos = []
        if self.token_atual().lexema != ")":
            argumentos.append(self.parse_Expr())
            while self.token_atual().lexema == ",":
                self.consumir(lexema_esperado=",")
                argumentos.append(self.parse_Expr())

        self.consumir(lexema_esperado=")")
        return {"TipoNodo": "ChamadaFuncaoUsuario", "Nome": nome_funcao, "Argumentos": argumentos, **pos}

    def parse_VarDecl(self):
        """Regra: VarDecl -> FORCE_FLOW ID '=' Expr ';'

        Declaração com valor inicial obrigatório: o tipo da variável não é escrito, o
        semântico o infere da expressão. Também é usada na inicialização do for.

        Exemplo:  FORCE_FLOW aura = 2 + 2 * 4;

        Retorna:
            dict: {"TipoNodo": "DeclaracaoVariavel", "Variavel": "aura", "Valor": expr, "Linha", "Coluna"}
                  (a posição é a do nome da variável)
        """
        self.consumir(lexema_esperado="FORCE_FLOW")
        pos = self.posicao()
        identificador = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(tipo_esperado="TOKEN_ASSIGN")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "DeclaracaoVariavel", "Variavel": identificador, "Valor": expr, **pos}

    def parse_Assignment(self):
        """Regra: Assignment -> ID '=' Expr

        Atribuição a uma variável já declarada. O ';' NÃO é consumido aqui, porque a mesma
        regra é usada no passo do for, que termina em ')': 'i = i + 1)'.

        Retorna:
            dict: {"TipoNodo": "Atribuicao", "Variavel": "i", "Valor": expr, "Linha", "Coluna"}
        """
        pos = self.posicao()
        identificador = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(tipo_esperado="TOKEN_ASSIGN")
        expr = self.parse_Expr()
        return {"TipoNodo": "Atribuicao", "Variavel": identificador, "Valor": expr, **pos}

    def parse_ForStmt(self):
        """Regra: ForStmt -> TRAINING_ROUTINE '(' VarDecl Expr ';' Assignment ')' Block

        O primeiro ';' do cabeçalho é consumido pelo próprio parse_VarDecl.

        Exemplo:
            TRAINING_ROUTINE (FORCE_FLOW i = 0; i WEAKER_THAN 3; i = i + 1) {
                TRANSMIT_HOLO(i);
            }

        Retorna:
            dict: {"TipoNodo": "LacoFor", "Inicializacao": DeclaracaoVariavel, "Condicao": expr,
                   "Atualizacao": Atribuicao, "Bloco": [comandos], "Linha", "Coluna"}
        """
        pos = self.posicao()
        self.consumir(lexema_esperado="TRAINING_ROUTINE")
        self.consumir(lexema_esperado="(")
        inicializacao = self.parse_VarDecl()
        condicao = self.parse_Expr()
        self.consumir(lexema_esperado=";")
        atualizacao = self.parse_Assignment()
        self.consumir(lexema_esperado=")")
        bloco = self.parse_Block()
        return {"TipoNodo": "LacoFor", "Inicializacao": inicializacao, "Condicao": condicao, "Atualizacao": atualizacao, "Bloco": bloco, **pos}

    def parse_IfStmt(self):
        """Regra: IfStmt -> TRUST_THE_FORCE '(' Expr ')' Block [FEEL_THE_DARK_SIDE Block]

        O else é opcional: depois do bloco do if, basta olhar se o próximo token é
        FEEL_THE_DARK_SIDE (decisão LL(1)). Como o else sempre exige um bloco com chaves,
        não existe a ambiguidade do "else pendurado" do C.

        Exemplo:
            TRUST_THE_FORCE (n STRONGER_THAN 2) { TRANSMIT_HOLO(n); }
            FEEL_THE_DARK_SIDE { TRANSMIT_HOLO(0); }

        Retorna:
            dict: {"TipoNodo": "CondicionalIf", "Condicao": expr, "BlocoIf": [comandos],
                   "BlocoElse": [comandos] ou None, "Linha", "Coluna"}
        """
        pos = self.posicao()
        self.consumir(lexema_esperado="TRUST_THE_FORCE")
        self.consumir(lexema_esperado="(")
        condicao = self.parse_Expr()
        self.consumir(lexema_esperado=")")
        bloco_if = self.parse_Block()
        bloco_else = None
        if self.token_atual().lexema == "FEEL_THE_DARK_SIDE":
            self.consumir(lexema_esperado="FEEL_THE_DARK_SIDE")
            bloco_else = self.parse_Block()
        return {"TipoNodo": "CondicionalIf", "Condicao": condicao, "BlocoIf": bloco_if, "BlocoElse": bloco_else, **pos}

    def parse_Block(self):
        """Regra: Block -> '{' StatementList '}'

        Retorna:
            list[dict]: os comandos do bloco (não existe nodo próprio para bloco).
        """
        self.consumir(lexema_esperado="{")
        statements = self.parse_StatementList()
        self.consumir(lexema_esperado="}")
        return statements

    def parse_FuncCall(self):
        """Regra: FuncCall -> TRANSMIT_HOLO '(' Expr ')' ';'

        Saída na tela (a função embutida da linguagem). Recebe exatamente uma expressão.

        Exemplo:  TRANSMIT_HOLO("Mestre " + nome);

        Retorna:
            dict: {"TipoNodo": "ChamadaFuncao", "Funcao": "TRANSMIT_HOLO", "Argumento": expr, "Linha", "Coluna"}
        """
        pos = self.posicao()
        self.consumir(lexema_esperado="TRANSMIT_HOLO")
        self.consumir(lexema_esperado="(")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=")")
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "ChamadaFuncao", "Funcao": "TRANSMIT_HOLO", "Argumento": expr, **pos}

    def parse_ReturnStmt(self):
        """Regra: ReturnStmt -> BECOME_ONE Expr ';'

        A expressão é obrigatória ('BECOME_ONE;' sozinho é erro sintático): uma função
        sem valor de retorno simplesmente termina. Se o BECOME_ONE está dentro de uma
        função é algo que o parser não confere; isso é papel do semântico.

        Exemplo:  BECOME_ONE n * fatorial(n - 1);

        Retorna:
            dict: {"TipoNodo": "Retorno", "Valor": expr, "Linha", "Coluna"}
        """
        pos = self.posicao()
        self.consumir(lexema_esperado="BECOME_ONE")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "Retorno", "Valor": expr, **pos}

    def parse_Expr(self):
        """Regra: Expr -> RelExpr { (ALLIANCE | DIVIDED | AND | OR) RelExpr }

        Nível de MENOR precedência. ALLIANCE (and) e DIVIDED (or) têm a MESMA precedência
        e associam à esquerda: 'a DIVIDED b ALLIANCE c' vira '(a or b) and c'
        (diferente de C/Python, em que 'and' prende mais que 'or').

        Exemplo:  base STRONGER_THAN 5 ALLIANCE nome EQUALS_THE_BALANCE "Yoda"
                  -> OperacaoLogica(ALLIANCE, (base > 5), (nome == "Yoda"))

        Retorna:
            dict: o nodo da expressão (OperacaoLogica, ou o que veio de parse_RelExpr se não houver operador).
        """
        nodo = self.parse_RelExpr()
        # Laço em vez de recursão à esquerda: cada volta pendura o nodo anterior à esquerda
        # do novo operador, o que dá associatividade à esquerda
        while self.token_atual().lexema in ["ALLIANCE", "DIVIDED", "AND", "OR"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_RelExpr()
            nodo = {"TipoNodo": "OperacaoLogica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_RelExpr(self):
        """Regra: RelExpr -> MathExpr { (STRONGER_THAN | WEAKER_THAN | EQUALS_THE_BALANCE | DISCORD) MathExpr }

        Comparações: > < == !=. Ficam abaixo das contas, então 'aura STRONGER_THAN 10 + 1'
        compara aura com 11.

        Retorna:
            dict: OperacaoRelacional {"Operador", "Esquerda", "Direita", "Linha", "Coluna"}
                  (posição do operador), ou o nodo de parse_MathExpr.
        """
        nodo = self.parse_MathExpr()
        while self.token_atual().lexema in ["STRONGER_THAN", "WEAKER_THAN", "EQUALS_THE_BALANCE", "DISCORD"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_MathExpr()
            nodo = {"TipoNodo": "OperacaoRelacional", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_MathExpr(self):
        """Regra: MathExpr -> Term { ('+' | '-') Term }

        Soma e subtração, associativas à esquerda: a - b - c = (a - b) - c.

        Retorna:
            dict: OperacaoMatematica com Operador "+" ou "-", ou o nodo de parse_Term.
        """
        nodo = self.parse_Term()
        while self.token_atual().lexema in ["+", "-"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_Term()
            nodo = {"TipoNodo": "OperacaoMatematica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_Term(self):
        """Regra: Term -> Primary { ('*' | '/') Primary }

        Multiplicação e divisão: precedência maior que + e -.
        Exemplo: 2 + 2 * 4 -> o '2 * 4' é montado aqui primeiro, e o '+' depois, em parse_MathExpr.

        Retorna:
            dict: OperacaoMatematica com Operador "*" ou "/", ou o nodo de parse_Primary.
        """
        nodo = self.parse_Primary()
        while self.token_atual().lexema in ["*", "/"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_Primary()
            nodo = {"TipoNodo": "OperacaoMatematica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_Primary(self):
        """Regra: Primary -> UserFuncCall | ID | INT | FLOAT | STRING | TIPO_VALOR | '(' Expr ')'

        O nível mais alto de precedência: os "átomos" de uma expressão. Os parênteses
        recomeçam do nível mais baixo (parse_Expr), por isso '(a + b) * c' soma primeiro.
        Parênteses não geram nodo: a própria forma da árvore já registra o agrupamento.

        Retorna:
            dict: ChamadaFuncaoUsuario, a expressão interna dos parênteses ou
                  {"TipoNodo": "LiteralOuVariavel", "Tipo": tipo do token, "Valor": lexema, "Linha", "Coluna"}.

        Lança:
            ErroCompilacao: "Esperava expressão, encontrou '...'" (ex.: 'FORCE_FLOW b = ;').
        """
        token = self.token_atual()
        # Chamada de função dentro de expressão (ex.: FORCE_FLOW x = dobro(2) + 1;).
        # Olha um token à frente (LL(1)): identificador seguido de '(' é chamada, senão é variável.
        # No semântico, o tipo dessa expressão é o tipo de retorno da função.
        if token.tipo == "TOKEN_IDENTIFIER" and self.pos + 1 < len(self.tokens) and self.tokens[self.pos + 1].lexema == "(":
            return self.parse_UserFuncCall()
        if token.tipo in ["TOKEN_IDENTIFIER", "TOKEN_INT_LITERAL", "TOKEN_FLOAT_LITERAL", "TOKEN_STRING_LITERAL", "TOKEN_TIPO_VALOR"]:
            self.consumir()
            return {"TipoNodo": "LiteralOuVariavel", "Tipo": token.tipo, "Valor": token.lexema, **self.posicao(token)}
        elif token.lexema == "(":
            self.consumir(lexema_esperado="(")
            expr = self.parse_Expr()
            self.consumir(lexema_esperado=")")
            return expr
        else:
            self.erro(f"Esperava expressão, encontrou '{self.descrever(token)}'")


# =============================================================================
# --- 3. ANALISADOR SEMÂNTICO (Tabela de Símbolos + Visitor) ---
# =============================================================================
#
# Fase que verifica se o programa FAZ SENTIDO, não só se está bem escrito.
# O sintático garante que "FORCE_FLOW x = nome * 2;" segue a gramática; o semântico descobre
# que 'nome' é PROPHECY (string) e que não dá para multiplicar string por número.
#
# Como funciona:
#   1. Percorre a AST gerada pelo parser usando o padrão Visitor (VisitanteAST).
#   2. Mantém uma Tabela de Símbolos com escopos aninhados (pilha de tabelas hash) para saber
#      o que foi declarado, onde e com qual tipo.
#   3. Cada expressão tem seu tipo calculado de baixo para cima (literais -> operações), e o
#      resultado é gravado no próprio nodo ("TipoInferido"), decorando a AST.
#   4. Os problemas vão para o RelatorioDiagnosticos como ERRO ou AVISO, com linha e coluna.
#
# Só roda se o léxico e o sintático terminarem sem erros (ver o main), porque uma AST
# incompleta geraria erros semânticos falsos.
#
# Entrada : a AST do parser + o RelatorioDiagnosticos.
# Saída   : a mesma AST, DECORADA ("TipoInferido" em cada expressão, "Coercoes" onde um
#           int vira float, "Assinatura" em cada função) e a TabelaSimbolos preenchida.
#
# O que é verificado:
#   - declarações: nome não declarado, declaração duplicada no mesmo escopo, parâmetro
#     repetido, função fora do escopo global, nome de função usado como variável e vice-versa;
#   - tipos: operandos de + - * /, comparações, operadores lógicos, condições de if/for
#     (precisam ser DESTINY), atribuições, argumentos e retornos; divisão por zero literal;
#   - funções: quantidade e tipo dos argumentos, BECOME_ONE fora de função, "nem todos os
#     caminhos retornam", função THE_VOID usada como valor;
#   - avisos (não bloqueiam): variável/parâmetro nunca lido, shadowing, código inalcançável,
#     chamada recursiva com retorno ainda desconhecido.
#
# Decisões de projeto:
#   - PADRÃO VISITOR: um método visitar_<TipoNodo> por construção (sem um if/elif gigante).
#     O GeradorTAC herda o mesmo despacho.
#   - PILHA DE ESCOPOS: cada função, bloco de if/else e for empilha uma tabela hash nova;
#     a busca de um nome desce do topo até o global. Permite shadowing e faz as variáveis
#     de um bloco sumirem quando ele termina.
#   - TIPO "erro": dado a expressões que já tiveram problema; é compatível com tudo, então
#     um erro não gera outros "em cascata". Nomes não declarados entram na tabela como
#     símbolos IMPLÍCITOS (tipo erro), para o mesmo erro não se repetir a cada uso.
#   - PASSADA ÚNICA: o programa é analisado de cima para baixo, uma vez só. Por isso uma
#     função precisa ser declarada antes de ser chamada; ela é registrada ANTES do próprio
#     corpo, o que permite recursão.
#   - INFERÊNCIA: o tipo de uma variável vem do valor inicial; o retorno de uma função sem
#     tipo declarado vem do primeiro BECOME_ONE (int e float misturados alargam para float).
#   - COERÇÃO: só int -> float (alargamento). Ela é ANOTADA na AST ("Coercoes"), e o
#     gerador de TAC transforma essa anotação em instruções int2float.

# Palavras de tipo da linguagem -> tipo interno usado pelo analisador.
# Internamente usamos nomes curtos (int, float...) para simplificar as regras de tipo.
TIPOS_DA_LINGUAGEM = {"KYBER_CRYSTAL": "int", "BALANCE": "float", "PROPHECY": "string", "DESTINY": "bool", "THE_VOID": "void"}
# Caminho inverso: tipo interno -> palavra JediLang (usado nas mensagens de erro)
NOMES_JEDI = {"int": "KYBER_CRYSTAL", "float": "BALANCE", "string": "PROPHECY", "bool": "DESTINY", "void": "THE_VOID"}
TIPOS_NUMERICOS = ("int", "float")
# "erro" é o tipo dado a expressões já com problema: ele é compatível com tudo, o que evita erros em cascata.
# Ex.: em 'FORCE_FLOW x = nome * 2;' o '*' já gera erro e x recebe tipo "erro"; depois,
# 'FORCE_FLOW y = x + 1;' não gera um segundo erro, porque "erro" + int é aceito em silêncio.
TIPO_ERRO = "erro"

# Textos amigáveis para as mensagens (categoria interna -> palavra com acento)
ROTULOS = {"variavel": "variável", "parametro": "parâmetro", "funcao": "função"}
# Operadores JediLang -> símbolo conhecido, para a mensagem mostrar ex.: 'STRONGER_THAN' (>)
OPERADORES_SIMBOLO = {
    "STRONGER_THAN": ">", "WEAKER_THAN": "<", "EQUALS_THE_BALANCE": "==", "DISCORD": "!=",
    "ALLIANCE": "and", "DIVIDED": "or", "AND": "and", "OR": "or",
}

def nome_tipo(tipo):
    """Formata um tipo interno para mensagens: mostra o nome da linguagem e o equivalente conhecido.

    Parâmetros:
        tipo (str): tipo interno ("int", "float", "string", "bool", "void" ou "erro").

    Retorna:
        str: ex.: "int" -> "KYBER_CRYSTAL (int)". Tipos sem nome na linguagem ("erro")
        voltam sem mudança.
    """
    if tipo in NOMES_JEDI:
        return f"{NOMES_JEDI[tipo]} ({tipo})"
    return tipo

def nome_operador(op):
    """Formata um operador para mensagens, com o símbolo equivalente quando houver.

    Parâmetros:
        op (str): o operador como escrito no código, ex.: "STRONGER_THAN" ou "+".

    Retorna:
        str: ex.: "STRONGER_THAN" -> "'STRONGER_THAN' (>)";  "+" -> "'+'".
    """
    simbolo = OPERADORES_SIMBOLO.get(op)
    return f"'{op}' ({simbolo})" if simbolo else f"'{op}'"


class Simbolo:
    """Uma entrada da tabela de símbolos: tudo o que o compilador sabe sobre um nome declarado.

    Variáveis e parâmetros usam 'tipo'. Funções usam 'parametros' e 'tipo_retorno'
    (o campo 'tipo' delas vale apenas "funcao").

    Atributos principais (detalhados ao lado de cada um no __init__):
        nome, categoria ("variavel" | "parametro" | "funcao"), tipo, escopo, nivel,
        linha, coluna, parametros, tipo_retorno, retorno_declarado, usado, implicito.

    Exemplo: 'COUNCIL_ORDER BALANCE media(BALANCE a, BALANCE b) {...}' vira
        Simbolo("media", "funcao", "funcao", ..., parametros=[Simbolo a, Simbolo b], tipo_retorno="float")
    """

    def __init__(self, nome, categoria, tipo, linha, coluna, parametros=None, tipo_retorno=None, implicito=False):
        """Cria o símbolo (o escopo e o nível são preenchidos depois, por TabelaSimbolos.declarar).

        Parâmetros:
            nome (str): o identificador, ex.: "aura".
            categoria (str): "variavel", "parametro" ou "funcao".
            tipo (str): tipo interno ("int", "float"...); para funções, "funcao".
            linha, coluna (int): onde o nome foi declarado.
            parametros (list[Simbolo] | None): só para funções; None = função implícita (desconhecida).
            tipo_retorno (str | None): só para funções; None = não declarado (será inferido).
            implicito (bool): True se o símbolo foi criado pela recuperação de erro.
        """
        self.nome = nome
        self.categoria = categoria          # "variavel", "parametro" ou "funcao"
        self.tipo = tipo                    # tipo interno: int, float, string, bool, void, erro (ou "funcao")
        self.escopo = None                  # nome do escopo onde foi declarado (preenchido pela tabela)
        self.nivel = None                   # profundidade do escopo (0 = global)
        self.linha = linha
        self.coluna = coluna
        self.parametros = parametros        # funções: lista de Simbolo dos parâmetros (None = desconhecida)
        self.tipo_retorno = tipo_retorno    # funções: None enquanto não declarado/inferido
        self.retorno_declarado = tipo_retorno is not None  # True = veio escrito no código; False = será inferido
        self.usado = False                  # vira True quando o valor é LIDO (base do aviso "nunca é lido")
        self.implicito = implicito          # criado pela recuperação de erro (nome não declarado)

    def descrever_tipo(self):
        """Retorna (str) o texto do tipo, para mensagens e para a tabela impressa.

        Variável/parâmetro: "KYBER_CRYSTAL (int)".
        Função: "(KYBER_CRYSTAL (int), ...) -> BALANCE (float)"; "(?) -> ?" se for implícita.
        Este texto também é gravado na AST como "Assinatura" da função.
        """
        if self.categoria != "funcao":
            return nome_tipo(self.tipo)
        if self.parametros is None:
            return "(?) -> ?"
        params = ", ".join(nome_tipo(p.tipo) for p in self.parametros)
        return f"({params}) -> {nome_tipo(self.tipo_retorno or 'void')}"


class Escopo:
    """Uma "camada" de declarações: o global, o corpo de uma função, um bloco if/else, um for...

    Atributos:
        nome (str): rótulo para mensagens e para a tabela impressa, ex.: "global",
            "funcao saudar", "bloco if (linha 24)".
        nivel (int): profundidade (0 = global, 1 = dentro de função/bloco, 2 = bloco dentro dele...).
        simbolos (dict[str, Simbolo]): a tabela hash deste escopo (nome -> Simbolo).
    """

    def __init__(self, nome, nivel):
        """Cria um escopo vazio.

        Parâmetros:
            nome (str): rótulo do escopo.
            nivel (int): profundidade na pilha de escopos.
        """
        self.nome = nome
        self.nivel = nivel
        self.simbolos = {}  # tabela hash: nome -> Simbolo


class TabelaSimbolos:
    """Tabela de símbolos com escopos aninhados: uma PILHA de tabelas hash.

    O topo é o escopo mais interno; a busca desce até o global.

    Exemplo, dentro de um if que está dentro da função 'saudar':
        pilha = [global, funcao saudar, bloco if]   <- topo
    buscar("x") procura primeiro no 'bloco if', depois em 'funcao saudar' e por último no 'global'.
    Ao sair do if, o escopo é desempilhado e as variáveis dele deixam de ser visíveis.

    Por que hash + pilha: inserir e buscar num escopo custam O(1) em média; entrar e sair
    de um bloco é só empilhar/desempilhar, sem precisar apagar nomes um por um.

    Atributos:
        pilha (list[Escopo]): escopos visíveis agora; pilha[0] é sempre o global.
        historico (list[Escopo]): todos os escopos já criados, na ordem (para imprimir no final
            e para o GeradorTAC saber quais nomes o usuário usou).
    """

    def __init__(self):
        """Cria a tabela já com o escopo "global" (nível 0) empilhado."""
        self.pilha = []
        self.historico = []  # todos os escopos já criados, na ordem (para imprimir no final)
        self.entrar_escopo("global")

    @property
    def escopo_atual(self):
        """Escopo (Escopo) do topo da pilha: onde as novas declarações entram."""
        return self.pilha[-1]

    @property
    def escopo_global(self):
        """Escopo (Escopo) global, o fundo da pilha (onde ficam as funções)."""
        return self.pilha[0]

    def entrar_escopo(self, nome):
        """Empilha um escopo novo; o nível é a altura atual da pilha.

        Parâmetros:
            nome (str): rótulo do escopo, ex.: "funcao dobro".

        Retorna:
            Escopo: o escopo criado.
        """
        escopo = Escopo(nome, len(self.pilha))
        self.pilha.append(escopo)
        self.historico.append(escopo)
        return escopo

    def sair_escopo(self):
        """Desempilha e devolve o escopo (Escopo) do topo.

        O analisador usa o escopo devolvido para avisar sobre variáveis não lidas. O escopo
        continua no 'historico', então ainda aparece na tabela impressa no final.
        """
        return self.pilha.pop()

    def declarar(self, simbolo, escopo=None):
        """Insere um símbolo num escopo, se o nome ainda não existir NELE.

        Só olha o escopo indicado: o mesmo nome num escopo externo NÃO é conflito (é shadowing).

        Parâmetros:
            simbolo (Simbolo): o símbolo a inserir (seus campos escopo/nivel são preenchidos aqui).
            escopo (Escopo | None): onde inserir; None = escopo atual (topo da pilha).

        Retorna:
            Simbolo | None: o símbolo conflitante se o nome já existe neste escopo
            (declaração duplicada); None se a inserção deu certo.
        """
        escopo = escopo or self.escopo_atual
        existente = escopo.simbolos.get(simbolo.nome)
        # Um símbolo implícito (criado na recuperação de erro) pode ser substituído pela declaração real
        if existente and not existente.implicito:
            return existente
        simbolo.escopo, simbolo.nivel = escopo.nome, escopo.nivel
        escopo.simbolos[simbolo.nome] = simbolo
        return None

    def buscar(self, nome):
        """Resolução de nomes: do escopo mais interno para o mais externo; vence o primeiro encontrado.

        Parâmetros:
            nome (str): identificador usado no código.

        Retorna:
            Simbolo | None: o símbolo visível com esse nome, ou None se não foi declarado.
        """
        for escopo in reversed(self.pilha):
            if nome in escopo.simbolos:
                return escopo.simbolos[nome]
        return None

    def buscar_em_escopos_externos(self, nome):
        """Procura o nome em todos os escopos, MENOS o atual. Usado para detectar shadowing.

        Parâmetros:
            nome (str): identificador que está sendo declarado.

        Retorna:
            Simbolo | None: o símbolo de fora que seria ocultado, ou None.
        """
        for escopo in reversed(self.pilha[:-1]):
            if nome in escopo.simbolos:
                return escopo.simbolos[nome]
        return None

    def imprimir(self):
        """Imprime TODOS os escopos já criados (inclusive os desempilhados), recuados pelo nível.

        Cada linha mostra: nome, categoria, tipo, posição da declaração e, se for o caso,
        a marca de símbolo implícito.
        """
        print("\n--- Tabela de Símbolos ---")
        for escopo in self.historico:
            recuo = "    " * escopo.nivel
            print(f"{recuo}Escopo '{escopo.nome}' (nível {escopo.nivel})")
            if not escopo.simbolos:
                print(f"{recuo}    (vazio)")
            for s in escopo.simbolos.values():
                marca = "  [implícito: criado na recuperação de erro]" if s.implicito else ""
                print(f"{recuo}    {s.nome:<16} {s.categoria:<10} {s.descrever_tipo():<45} linha {s.linha}, coluna {s.coluna}{marca}")


class VisitanteAST:
    """Base do padrão Visitor: cada nodo é despachado para o método visitar_<TipoNodo>.

    Ex.: um nodo {"TipoNodo": "CondicionalIf", ...} chama self.visitar_CondicionalIf(nodo).
    Assim, a lógica de cada construção fica num método próprio, sem um if/elif gigante,
    e outra fase pode herdar desta classe e reaproveitar o despacho. É o que acontece:
    AnalisadorSemantico e GeradorTAC herdam daqui.

    Como a AST é feita de dicts (e não de classes com accept()), o despacho usa o nome
    guardado em "TipoNodo" e getattr para achar o método.
    """

    def visitar(self, nodo):
        """Chama o método visitar_<TipoNodo> correspondente ao nodo e devolve o que ele retornar.

        Parâmetros:
            nodo (dict): qualquer nodo da AST (precisa ter a chave "TipoNodo").

        Retorna:
            o retorno do método específico (no semântico: o tipo da expressão ou None;
            no TAC: o operando com o resultado ou None).
        """
        metodo = getattr(self, f"visitar_{nodo['TipoNodo']}", self.visitar_generico)
        return metodo(nodo)

    def visitar_generico(self, nodo):
        """Chamado quando não existe visitar_<TipoNodo>: sinaliza um nodo sem tratamento.

        Parâmetros:
            nodo (dict): o nodo sem visitante.

        Lança:
            NotImplementedError: sempre (indica um esquecimento no compilador, não no programa JediLang).
        """
        raise NotImplementedError(f"Nenhum visitante para o nodo '{nodo['TipoNodo']}'")


class AnalisadorSemantico(VisitanteAST):
    """Fase 3: percorre a AST com o padrão Visitor, verificando declarações, escopos e tipos.

    Comandos retornam None; expressões retornam seu tipo e são anotadas com "TipoInferido".
    Também pode anotar "Coercoes" (conversões int -> float), e as funções ganham "Assinatura".

    Atributos:
        diagnosticos (RelatorioDiagnosticos): onde erros e avisos semânticos são registrados.
        tabela (TabelaSimbolos): a tabela de símbolos com a pilha de escopos.
        funcoes_ativas (list[Simbolo]): pilha das funções cujo corpo está sendo analisado.
            Vazia = estamos no código global (BECOME_ONE aqui é erro).

    Uso:
        tabela = AnalisadorSemantico(diagnosticos).analisar(ast)   # 'ast' sai decorada
    """

    def __init__(self, diagnosticos):
        """Cria o analisador com uma tabela de símbolos nova (só com o escopo global).

        Parâmetros:
            diagnosticos (RelatorioDiagnosticos): relatório compartilhado com as outras fases.
        """
        self.diagnosticos = diagnosticos
        self.tabela = TabelaSimbolos()
        self.funcoes_ativas = []  # pilha de funções sendo analisadas (para validar BECOME_ONE)

    def analisar(self, ast):
        """Ponto de entrada: visita a AST inteira (decorando-a) e devolve a tabela para impressão.

        Parâmetros:
            ast (dict): o nodo Programa produzido pelo parser (é modificado no lugar).

        Retorna:
            TabelaSimbolos: a tabela com todos os escopos criados durante a análise.
        """
        self.visitar(ast)
        return self.tabela

    # --- Utilitários: mensagens, escopos e declarações ---

    def erro(self, mensagem, nodo):
        """Registra um ERRO semântico na posição do nodo.

        Parâmetros:
            mensagem (str): descrição do erro.
            nodo (dict): nodo da AST (ou qualquer dict com "Linha" e "Coluna"); a posição
                vem dele, gravada pelo parser.
        """
        self.diagnosticos.erro("Semântico", mensagem, nodo.get("Linha"), nodo.get("Coluna"))

    def aviso(self, mensagem, nodo):
        """Registra um AVISO semântico na posição do nodo (mesmos parâmetros de erro())."""
        self.diagnosticos.aviso("Semântico", mensagem, nodo.get("Linha"), nodo.get("Coluna"))

    def entrar_escopo(self, nome):
        """Abre um escopo novo na tabela de símbolos.

        Parâmetros:
            nome (str): rótulo do escopo, ex.: "bloco if (linha 13)".
        """
        self.tabela.entrar_escopo(nome)

    def sair_escopo(self):
        """Fecha o escopo atual e avisa sobre as variáveis dele que nunca foram lidas.

        Ao fechar um escopo, ninguém mais pode ler as variáveis dele: é a hora certa de avisar.
        """
        self.avisar_nao_usados(self.tabela.sair_escopo())

    def avisar_nao_usados(self, escopo):
        """Gera AVISO (não erro) para variáveis/parâmetros declarados cujo valor nunca foi lido.

        Funções não entram, nem símbolos implícitos (esses já geraram erro de "não declarada").

        Parâmetros:
            escopo (Escopo): o escopo que acabou de ser fechado (ou o global, no final).

        Exemplo:  FORCE_FLOW y = x + 1;   (y nunca aparece depois)
                  -> AVISO "O valor de 'y' (variável) nunca é lido."
        """
        for s in escopo.simbolos.values():
            if s.categoria in ("variavel", "parametro") and not s.usado and not s.implicito:
                self.aviso(f"O valor de '{s.nome}' ({ROTULOS[s.categoria]}) nunca é lido.", {"Linha": s.linha, "Coluna": s.coluna})

    def declarar(self, simbolo):
        """Insere o símbolo no escopo atual e reporta dois casos.

        - ERRO: o nome já existe NESTE escopo (declaração duplicada, inclusive parâmetro repetido);
        - AVISO: o nome existe num escopo EXTERNO (shadowing: a declaração nova esconde a antiga).

        Parâmetros:
            simbolo (Simbolo): variável, parâmetro ou função a declarar.

        Exemplos:
            FORCE_FLOW vidas = 3;  FORCE_FLOW vidas = 5;     -> ERRO: declaração duplicada
            FORCE_FLOW base = 10;  TRUST_THE_FORCE (...) { FORCE_FLOW base = 99; }   -> AVISO: shadowing
        """
        pos = {"Linha": simbolo.linha, "Coluna": simbolo.coluna}
        sombra = self.tabela.buscar_em_escopos_externos(simbolo.nome)  # busca antes de inserir
        conflito = self.tabela.declarar(simbolo)
        if conflito:
            self.erro(f"Declaração duplicada de '{simbolo.nome}': já existe {ROTULOS[conflito.categoria]} com esse nome "
                      f"no escopo '{conflito.escopo}' (linha {conflito.linha}, coluna {conflito.coluna}).", pos)
        elif sombra and not sombra.implicito:
            self.aviso(f"A declaração de '{simbolo.nome}' oculta (shadowing) {ROTULOS[sombra.categoria]} do escopo "
                       f"'{sombra.escopo}' (linha {sombra.linha}, coluna {sombra.coluna}).", pos)

    def declarar_implicito(self, nome, categoria, nodo):
        """Recuperação: registra um nome NÃO declarado com tipo 'erro', para não repetir a mesma mensagem a cada uso.

        Ex.: 'TRANSMIT_HOLO(poder);' gera "não declarada"; no 'TRANSMIT_HOLO(poder + 1);' seguinte,
        'poder' já está na tabela (implícito, tipo erro) e nada mais é reportado.

        Parâmetros:
            nome (str): o identificador que não foi encontrado.
            categoria (str): "variavel" ou "funcao" (conforme o uso que gerou o erro).
            nodo (dict): nodo onde o nome foi usado (dá a posição para a tabela impressa).
        """
        simbolo = Simbolo(nome, categoria, TIPO_ERRO, nodo["Linha"], nodo["Coluna"], implicito=True)
        simbolo.usado = True  # não gera o aviso "nunca é lido"
        # Funções vivem no escopo global; variáveis implícitas ficam no escopo atual
        escopo = self.tabela.escopo_global if categoria == "funcao" else None
        self.tabela.declarar(simbolo, escopo)

    def resolver_tipo(self, lexema, nodo, permitir_void):
        """Converte a palavra de tipo escrita no código (parâmetro ou retorno) para o tipo interno.

        Rejeita valores usados como tipo (LIGHT/DARK) e THE_VOID em parâmetros.

        Parâmetros:
            lexema (str): a palavra escrita, ex.: "KYBER_CRYSTAL" ou "LIGHT".
            nodo (dict): onde reportar o erro (a função ou o parâmetro).
            permitir_void (bool): True para tipo de retorno; False para parâmetros.

        Retorna:
            str: o tipo interno ("int", "float"...), ou "erro" se a palavra não é um tipo válido.

        Exemplo:  COUNCIL_ORDER PROPHECY titulo(LIGHT flag)
                  -> ERRO "'LIGHT' é um valor, não um tipo..."
        """
        tipo = TIPOS_DA_LINGUAGEM.get(lexema)
        if tipo is None:
            self.erro(f"'{lexema}' é um valor, não um tipo. Use KYBER_CRYSTAL, BALANCE, PROPHECY ou DESTINY.", nodo)
            return TIPO_ERRO
        if tipo == "void" and not permitir_void:
            self.erro("Parâmetros não podem ser do tipo THE_VOID.", nodo)
            return TIPO_ERRO
        return tipo

    def verificar_compatibilidade(self, tipo_destino, tipo_origem, contexto, nodo_erro, nodo_anotar, chave):
        """Regras de atribuição: tipos iguais, ou coerção implícita int -> float.

        É a mesma regra para os três lugares onde um valor "entra" num lugar tipado:
          - atribuição (x = valor), - argumento de função (param <- arg), - retorno (BECOME_ONE valor).
        int -> float é ALARGAMENTO (não perde informação): permitido e anotado em "Coercoes".
        float -> int é ESTREITAMENTO (perderia a parte decimal): proibido.
        Se qualquer lado for "erro", aceita em silêncio (o erro original já foi reportado).

        Parâmetros:
            tipo_destino (str): tipo do lugar que recebe (variável, parâmetro ou retorno da função).
            tipo_origem (str): tipo do valor que chega.
            contexto (str): trecho da mensagem, ex.: "ao atribuir à variável 'x'".
            nodo_erro (dict): onde o '^' vai apontar (o valor).
            nodo_anotar (dict): nodo que recebe a anotação "Coercoes" (o comando ou a chamada).
            chave (str): chave dentro de "Coercoes", ex.: "Valor" ou "Argumento 1".

        Retorna:
            bool: True se compatível; False se incompatível (o erro já foi registrado).

        Exemplos:
            vidas = 2.5;          (vidas é KYBER_CRYSTAL) -> ERRO: BALANCE -> KYBER_CRYSTAL
            total = base;         (total BALANCE, base KYBER_CRYSTAL) -> ok, "Coercoes": {"Valor": "int -> float"}
        """
        if TIPO_ERRO in (tipo_destino, tipo_origem) or tipo_destino == tipo_origem:
            return True
        if tipo_destino == "float" and tipo_origem == "int":
            nodo_anotar.setdefault("Coercoes", {})[chave] = "int -> float"
            return True
        detalhe = ""
        if tipo_destino == "int" and tipo_origem == "float":
            detalhe = " (não há conversão implícita de BALANCE para KYBER_CRYSTAL: perderia a parte decimal)"
        self.erro(f"Tipos incompatíveis {contexto}: esperado {nome_tipo(tipo_destino)}, encontrado {nome_tipo(tipo_origem)}{detalhe}.", nodo_erro)
        return False

    def anotar_coercoes(self, nodo, tipo_esq, tipo_dir):
        """Numa operação que resulta em float, marca na AST qual operando int precisa virar float.

        Ex.: base * taxa (int * float) -> "Coercoes": {"Esquerda": "int -> float"}
        Na divisão, os DOIS lados int são marcados, porque '/' é sempre divisão real.

        Parâmetros:
            nodo (dict): o nodo da operação binária (recebe a chave "Coercoes").
            tipo_esq (str): tipo do operando da esquerda.
            tipo_dir (str): tipo do operando da direita.
        """
        for lado, tipo in (("Esquerda", tipo_esq), ("Direita", tipo_dir)):
            if tipo == "int":
                nodo.setdefault("Coercoes", {})[lado] = "int -> float"

    def sempre_retorna(self, comandos):
        """Retorna (bool) True se todo caminho pelos comandos termina em BECOME_ONE.

        Um bloco "sempre retorna" se tiver um BECOME_ONE direto, ou um if COM else em que os dois
        lados sempre retornam. Um if sem else não garante nada (a condição pode ser falsa), e um
        for também não (pode rodar zero vezes). Usado para "nem todos os caminhos retornam"
        e para "código inalcançável". É uma análise conservadora: não avalia condições.

        Parâmetros:
            comandos (list[dict]): lista de comandos de um bloco.

        Exemplo:
            TRUST_THE_FORCE (n WEAKER_THAN 2) { BECOME_ONE 1; }
            BECOME_ONE n * fatorial(n - 1);          -> True (o último comando retorna)
        """
        for comando in comandos:
            if comando["TipoNodo"] == "Retorno":
                return True
            if (comando["TipoNodo"] == "CondicionalIf" and comando["BlocoElse"] is not None
                    and self.sempre_retorna(comando["BlocoIf"]) and self.sempre_retorna(comando["BlocoElse"])):
                return True
        return False

    def visitar_bloco(self, comandos):
        """Visita uma lista de comandos em ordem, detectando código inalcançável.

        Se um comando garantidamente retorna, o que vem depois nunca executa: avisa
        "código inalcançável" (uma vez por bloco), mas continua analisando esses comandos,
        para que erros dentro deles também apareçam. Não abre escopo: quem chama decide.

        Parâmetros:
            comandos (list[dict]): os comandos do bloco.
        """
        retornou, avisado = False, False
        for comando in comandos:
            if retornou and not avisado:
                self.aviso("Código inalcançável: este comando vem depois de um BECOME_ONE.", comando)
                avisado = True  # avisa só uma vez por bloco
            self.visitar(comando)
            # Só dentro de função: no global, BECOME_ONE já é erro e não deve gerar também
            # o aviso de código inalcançável
            if self.funcoes_ativas and self.sempre_retorna([comando]):
                retornou = True

    def verificar_condicao(self, expr, comando):
        """Confere que a condição de TRUST_THE_FORCE ou TRAINING_ROUTINE é DESTINY (bool).

        Não há conversão "número vira verdadeiro" como em C: TRUST_THE_FORCE (vidas) é erro.

        Parâmetros:
            expr (dict): a expressão da condição.
            comando (str): "TRUST_THE_FORCE" ou "TRAINING_ROUTINE" (entra na mensagem).
        """
        tipo = self.visitar(expr)
        if tipo not in ("bool", TIPO_ERRO):
            self.erro(f"A condição de {comando} deve ser {nome_tipo('bool')}, ou seja, LIGHT ou DARK, mas é {nome_tipo(tipo)}.", expr)

    # --- Comandos ---

    def visitar_Programa(self, nodo):
        """Raiz da AST: analisa o corpo no escopo global.

        O global nunca é desempilhado, então os avisos de "nunca é lido" dele são feitos
        aqui, no final.

        Parâmetros:
            nodo (dict): {"TipoNodo": "Programa", "Corpo": [...]}
        """
        self.visitar_bloco(nodo["Corpo"])
        self.avisar_nao_usados(self.tabela.escopo_global)

    def visitar_DeclaracaoVariavel(self, nodo):
        """FORCE_FLOW x = <expr>;   A linguagem não escreve o tipo: ele é INFERIDO do valor inicial.

        O tipo fica fixo a partir daí (tipagem estática com inferência).

        Regras verificadas:
          - o valor é analisado ANTES de declarar x (em 'FORCE_FLOW x = x;' o x da direita
            precisa ser um x que já existia);
          - o valor não pode ser THE_VOID (ex.: resultado de função sem retorno): ERRO, e x
            recebe o tipo "erro";
          - nome repetido no mesmo escopo é ERRO; nome que oculta outro de fora é AVISO.

        Parâmetros:
            nodo (dict): DeclaracaoVariavel {"Variavel", "Valor", "Linha", "Coluna"}.

        Exemplo:  FORCE_FLOW total = base * taxa;   -> total: BALANCE (float)
        """
        nome = nodo["Variavel"]
        tipo = self.visitar(nodo["Valor"])  # antes de declarar: 'FORCE_FLOW x = x;' não enxerga o novo x
        if tipo == "void":
            self.erro(f"Não é possível inferir o tipo de '{nome}': THE_VOID não é um valor utilizável.", nodo["Valor"])
            tipo = TIPO_ERRO
        self.declarar(Simbolo(nome, "variavel", tipo, nodo["Linha"], nodo["Coluna"]))

    def visitar_Atribuicao(self, nodo):
        """x = <expr>;   A variável precisa existir e o valor precisa caber no tipo dela.

        Regras verificadas:
          - x precisa estar declarada num escopo visível (senão ERRO + símbolo implícito);
          - x não pode ser uma função;
          - o tipo do valor precisa ser compatível (verificar_compatibilidade: iguais, ou int -> float).
        Atribuir não marca 'usado': escrever numa variável não é ler o valor dela.

        Parâmetros:
            nodo (dict): Atribuicao {"Variavel", "Valor", "Linha", "Coluna"}.

        Exemplo:  vidas = 2.5;   (vidas é KYBER_CRYSTAL) -> ERRO: tipos incompatíveis
        """
        nome = nodo["Variavel"]
        tipo_valor = self.visitar(nodo["Valor"])
        simbolo = self.tabela.buscar(nome)
        if simbolo is None:
            self.erro(f"Variável '{nome}' não declarada. Use 'FORCE_FLOW {nome} = ...;' para declará-la.", nodo)
            self.declarar_implicito(nome, "variavel", nodo)
            return
        if simbolo.categoria == "funcao":
            if not simbolo.implicito:
                self.erro(f"'{nome}' é uma função e não pode receber atribuição.", nodo)
            return
        self.verificar_compatibilidade(simbolo.tipo, tipo_valor, f"ao atribuir à variável '{nome}'", nodo["Valor"], nodo, "Valor")

    def visitar_DeclaracaoFuncao(self, nodo):
        """COUNCIL_ORDER [TIPO] nome(params) { ... }

        Passos: (1) só no global; (2) resolve os tipos de retorno e dos parâmetros; (3) registra a
        função ANTES do corpo (permite recursão); (4) abre o escopo da função com os parâmetros;
        (5) analisa o corpo; (6) confere se todos os caminhos retornam; (7) grava a assinatura na AST.

        Regras verificadas:
          - COUNCIL_ORDER dentro de bloco é ERRO;
          - tipo de retorno/parâmetro precisa ser um tipo (LIGHT/DARK não); parâmetro não pode ser THE_VOID;
          - nome de função repetido e parâmetro repetido são ERRO (declaração duplicada);
          - retorno DECLARADO e algum caminho sem BECOME_ONE: ERRO; retorno INFERIDO: só AVISO;
          - sem nenhum BECOME_ONE, a função é THE_VOID.

        Parâmetros:
            nodo (dict): DeclaracaoFuncao {"Nome", "TipoRetorno", "Parametros", "Bloco", "Linha", "Coluna"}.
                Ganha a chave "Assinatura", ex.: "(BALANCE (float), BALANCE (float)) -> BALANCE (float)".
        """
        nome = nodo["Nome"]
        if self.tabela.escopo_atual.nivel > 0:
            self.erro(f"A função '{nome}' deve ser declarada no escopo global (COUNCIL_ORDER não pode ficar dentro de blocos).", nodo)

        tipo_retorno = None
        if nodo.get("TipoRetorno"):
            tipo_retorno = self.resolver_tipo(nodo["TipoRetorno"], nodo, permitir_void=True)

        parametros = [Simbolo(p["Nome"], "parametro", self.resolver_tipo(p["Tipo"], p, permitir_void=False), p["Linha"], p["Coluna"])
                      for p in nodo["Parametros"]]
        funcao = Simbolo(nome, "funcao", "funcao", nodo["Linha"], nodo["Coluna"], parametros=parametros, tipo_retorno=tipo_retorno)
        self.declarar(funcao)  # declarada antes do corpo: permite recursão

        self.entrar_escopo(f"funcao {nome}")
        for parametro in parametros:
            self.declarar(parametro)  # parâmetros duplicados caem como declaração duplicada
        # Empilha a função: o BECOME_ONE do corpo sabe a qual função pertence
        self.funcoes_ativas.append(funcao)
        self.visitar_bloco(nodo["Bloco"])
        self.funcoes_ativas.pop()
        self.sair_escopo()

        # Verificação de caminhos de retorno, depois de analisar o corpo inteiro:
        #   - retorno DECLARADO e algum caminho sem BECOME_ONE -> ERRO (a promessa de tipo foi quebrada)
        #   - retorno INFERIDO e algum caminho sem BECOME_ONE  -> só AVISO
        if funcao.tipo_retorno is None:
            funcao.tipo_retorno = "void"  # nenhum BECOME_ONE: função sem retorno
        elif funcao.tipo_retorno not in ("void", TIPO_ERRO) and not self.sempre_retorna(nodo["Bloco"]):
            if funcao.retorno_declarado:
                self.erro(f"A função '{nome}' declara retorno {nome_tipo(funcao.tipo_retorno)}, mas nem todos os caminhos executam BECOME_ONE.", nodo)
            else:
                self.aviso(f"Nem todos os caminhos da função '{nome}' executam BECOME_ONE.", nodo)
        nodo["Assinatura"] = funcao.descrever_tipo()

    def visitar_Retorno(self, nodo):
        """BECOME_ONE <expr>;   Precisa estar dentro de uma função.

        Regras verificadas:
          - fora de função: ERRO;
          - com retorno DECLARADO: o valor precisa ser compatível (int -> float é aceito
            e anotado em "Coercoes"; float -> int é ERRO);
          - sem retorno declarado: o primeiro BECOME_ONE DEFINE o tipo (inferência); se outro
            BECOME_ONE misturar int e float, o retorno é alargado para float; qualquer outra
            diferença é ERRO.

        Parâmetros:
            nodo (dict): Retorno {"Valor", "Linha", "Coluna"}.

        Exemplo:  COUNCIL_ORDER KYBER_CRYSTAL dobro(KYBER_CRYSTAL n) { BECOME_ONE n * 2.0; }
                  -> ERRO: retorno BALANCE numa função KYBER_CRYSTAL
        """
        tipo = self.visitar(nodo["Valor"])
        if not self.funcoes_ativas:
            self.erro("BECOME_ONE só pode ser usado dentro de uma função (COUNCIL_ORDER).", nodo)
            return
        funcao = self.funcoes_ativas[-1]
        if funcao.tipo_retorno is None:
            funcao.tipo_retorno = tipo  # sem tipo declarado: o primeiro BECOME_ONE define o retorno (inferência)
        elif not funcao.retorno_declarado and {funcao.tipo_retorno, tipo} == {"int", "float"}:
            funcao.tipo_retorno = "float"  # inferência: alarga int para float
        else:
            self.verificar_compatibilidade(funcao.tipo_retorno, tipo, f"no retorno da função '{funcao.nome}'", nodo["Valor"], nodo, "Valor")

    def visitar_CondicionalIf(self, nodo):
        """TRUST_THE_FORCE (cond) { ... } FEEL_THE_DARK_SIDE { ... }

        A condição é avaliada no escopo de fora; cada bloco ganha um escopo próprio, então uma
        variável declarada dentro do if não existe depois dele (nem no else).

        Regras verificadas:
          - a condição precisa ser DESTINY (bool);
          - os comandos dos blocos são analisados normalmente, cada bloco no seu escopo.

        Parâmetros:
            nodo (dict): CondicionalIf {"Condicao", "BlocoIf", "BlocoElse", "Linha", "Coluna"}.
        """
        self.verificar_condicao(nodo["Condicao"], "TRUST_THE_FORCE")
        self.entrar_escopo(f"bloco if (linha {nodo['Linha']})")
        self.visitar_bloco(nodo["BlocoIf"])
        self.sair_escopo()
        if nodo["BlocoElse"] is not None:
            self.entrar_escopo(f"bloco else (linha {nodo['Linha']})")
            self.visitar_bloco(nodo["BlocoElse"])
            self.sair_escopo()

    def visitar_LacoFor(self, nodo):
        """TRAINING_ROUTINE (FORCE_FLOW i = 0; i WEAKER_THAN n; i = i + 1) { ... }

        Escopo do cabeçalho (variável de controle) + escopo do corpo.
        'i' vive no escopo do cabeçalho: é visível na condição, na atualização e no corpo,
        mas não depois do laço. O corpo tem escopo próprio, aninhado dentro do cabeçalho.

        Regras verificadas:
          - a inicialização é uma declaração comum (tipo inferido);
          - a condição precisa ser DESTINY (bool);
          - a atualização é uma atribuição comum (o tipo precisa ser compatível).

        Parâmetros:
            nodo (dict): LacoFor {"Inicializacao", "Condicao", "Atualizacao", "Bloco", "Linha", "Coluna"}.
        """
        self.entrar_escopo(f"for (linha {nodo['Linha']})")
        self.visitar(nodo["Inicializacao"])
        self.verificar_condicao(nodo["Condicao"], "TRAINING_ROUTINE")
        self.visitar(nodo["Atualizacao"])
        self.entrar_escopo(f"bloco for (linha {nodo['Linha']})")
        self.visitar_bloco(nodo["Bloco"])
        self.sair_escopo()
        self.sair_escopo()

    def visitar_ChamadaFuncao(self, nodo):
        """TRANSMIT_HOLO(<expr>);   Função embutida de saída.

        Regra verificada: aceita qualquer tipo, exceto o resultado de uma função THE_VOID
        (não há valor a imprimir).

        Parâmetros:
            nodo (dict): ChamadaFuncao {"Funcao": "TRANSMIT_HOLO", "Argumento", "Linha", "Coluna"}.

        Exemplo:  TRANSMIT_HOLO(anunciar("oi"));   (anunciar não tem BECOME_ONE) -> ERRO
        """
        tipo = self.visitar(nodo["Argumento"])  # TRANSMIT_HOLO aceita qualquer tipo com valor
        if tipo == "void" and nodo["Argumento"]["TipoNodo"] == "ChamadaFuncaoUsuario":
            self.erro(f"A função '{nodo['Argumento']['Nome']}' não retorna valor (THE_VOID); não há o que transmitir com TRANSMIT_HOLO.", nodo["Argumento"])

    def visitar_ChamadaFuncaoUsuario(self, nodo):
        """nome(args)   Funciona como comando e como expressão.

        Verifica, em ordem:
          1. a função existe?  2. o nome é mesmo uma função (e não uma variável)?
          3. a quantidade de argumentos bate?  4. o tipo de cada argumento é compatível com o parâmetro?
        O tipo da expressão é o tipo de retorno da função. Argumento int em parâmetro
        BALANCE é aceito e anotado em "Coercoes" ("Argumento 1": "int -> float"...).
        Se a chamada é recursiva e o retorno ainda não foi inferido, gera um AVISO.

        Parâmetros:
            nodo (dict): ChamadaFuncaoUsuario {"Nome", "Argumentos", "Linha", "Coluna"}.

        Retorna:
            str: o tipo de retorno da função ("erro" se a chamada for inválida).

        Exemplos:
            dobro(1);        (dobro espera 2 argumentos) -> ERRO de quantidade
            voar(1);         (não declarada)             -> ERRO; 'voar(2);' depois não repete
        """
        nome = nodo["Nome"]
        tipos_args = [self.visitar(arg) for arg in nodo["Argumentos"]]  # erros nos argumentos aparecem mesmo se a função não existir
        simbolo = self.tabela.buscar(nome)
        if simbolo is None:
            self.erro(f"Função '{nome}' não declarada (declare-a com COUNCIL_ORDER antes de chamá-la).", nodo)
            self.declarar_implicito(nome, "funcao", nodo)
            return TIPO_ERRO
        simbolo.usado = True
        if simbolo.categoria != "funcao":
            if not simbolo.implicito:
                self.erro(f"'{nome}' é {ROTULOS[simbolo.categoria]} do tipo {simbolo.descrever_tipo()}, não uma função; não pode ser chamado.", nodo)
            return TIPO_ERRO
        if simbolo.parametros is None:
            return TIPO_ERRO  # função implícita: o erro já foi reportado

        parametros = simbolo.parametros
        if len(tipos_args) != len(parametros):
            self.erro(f"A função '{nome}' espera {len(parametros)} argumento(s), mas recebeu {len(tipos_args)}. "
                      f"Assinatura: {nome}{simbolo.descrever_tipo()}.", nodo)
        else:
            for i, (arg, tipo_arg, param) in enumerate(zip(nodo["Argumentos"], tipos_args, parametros), start=1):
                self.verificar_compatibilidade(param.tipo, tipo_arg, f"no argumento {i} de '{nome}' (parâmetro '{param.nome}')",
                                               arg, nodo, f"Argumento {i}")
        if simbolo.tipo_retorno is None:
            # Chamada recursiva antes de qualquer BECOME_ONE: o retorno ainda não foi inferido
            self.aviso(f"O tipo de retorno de '{nome}' ainda não é conhecido nesta chamada recursiva, então ela não pode ser verificada. "
                       f"Declare-o (ex.: COUNCIL_ORDER KYBER_CRYSTAL {nome}(...)).", nodo)
        tipo = simbolo.tipo_retorno or TIPO_ERRO
        nodo["TipoInferido"] = tipo
        return tipo

    # --- Expressões ---
    # Cada visitar_* de expressão devolve o tipo resultante e o grava em nodo["TipoInferido"].
    # Os tipos sobem pela árvore: as folhas (literais/variáveis) dão o tipo, as operações combinam.

    def visitar_LiteralOuVariavel(self, nodo):
        """Folha da árvore: o tipo de um literal ou de uma variável.

        Regras de tipo:
          - literal: o tipo vem do próprio token (5 -> int, 2.5 -> float, "a" -> string,
            LIGHT/DARK -> bool, THE_VOID -> void);
          - palavra de tipo usada como valor (ex.: KYBER_CRYSTAL + 1): ERRO;
          - identificador: o tipo vem da tabela de símbolos (tipo_do_identificador).

        Parâmetros:
            nodo (dict): LiteralOuVariavel {"Tipo": tipo do token, "Valor": lexema, "Linha", "Coluna"}.

        Retorna:
            str: o tipo interno (também gravado em nodo["TipoInferido"]).
        """
        tipo_token, valor = nodo["Tipo"], nodo["Valor"]
        if tipo_token == "TOKEN_INT_LITERAL":
            tipo = "int"
        elif tipo_token == "TOKEN_FLOAT_LITERAL":
            tipo = "float"
        elif tipo_token == "TOKEN_STRING_LITERAL":
            tipo = "string"
        elif tipo_token == "TOKEN_TIPO_VALOR":
            if valor in ("LIGHT", "DARK"):
                tipo = "bool"
            elif valor == "THE_VOID":
                tipo = "void"
            else:
                self.erro(f"'{valor}' é um tipo, não um valor; não pode ser usado em expressões.", nodo)
                tipo = TIPO_ERRO
        else:
            tipo = self.tipo_do_identificador(nodo)
        nodo["TipoInferido"] = tipo
        return tipo

    def tipo_do_identificador(self, nodo):
        """Resolve uma variável usada numa expressão: precisa estar declarada e não pode ser uma função.

        Marca o símbolo como 'usado' (o valor foi lido), o que evita o aviso "nunca é lido".

        Parâmetros:
            nodo (dict): LiteralOuVariavel com "Tipo" == "TOKEN_IDENTIFIER".

        Retorna:
            str: o tipo da variável, ou "erro" se não declarada (vira símbolo implícito) ou se for função.
        """
        nome = nodo["Valor"]
        simbolo = self.tabela.buscar(nome)
        if simbolo is None:
            self.erro(f"Variável '{nome}' não declarada.", nodo)
            self.declarar_implicito(nome, "variavel", nodo)
            return TIPO_ERRO
        simbolo.usado = True
        if simbolo.categoria == "funcao":
            if not simbolo.implicito:
                self.erro(f"'{nome}' é uma função e não pode ser usada como valor.", nodo)
            return TIPO_ERRO
        return simbolo.tipo

    def visitar_OperacaoMatematica(self, nodo):
        """+ - * /   Calcula o tipo de uma operação aritmética.

        Regras de tipo:
          string + string         -> string (concatenação; só o '+')
          int  op int             -> int    (exceto '/', que dá float)
          int  op float (ou inv.) -> float  (o int sofre coerção, anotada em "Coercoes")
          qualquer outra mistura  -> ERRO (resultado "erro")
          algum operando "erro"   -> "erro", sem nova mensagem (evita cascata)
        Também acusa divisão por zero quando o divisor é o literal 0 ou 0.0.

        Parâmetros:
            nodo (dict): OperacaoMatematica {"Operador", "Esquerda", "Direita", "Linha", "Coluna"}.

        Retorna:
            str: o tipo do resultado (também gravado em nodo["TipoInferido"]).

        Exemplo:  FORCE_FLOW x = nome * 2;   (nome é PROPHECY) -> ERRO: '*' entre PROPHECY e KYBER_CRYSTAL
        """
        esq, dir_ = self.visitar(nodo["Esquerda"]), self.visitar(nodo["Direita"])
        op = nodo["Operador"]
        if TIPO_ERRO in (esq, dir_):
            tipo = TIPO_ERRO
        elif op == "+" and esq == dir_ == "string":
            tipo = "string"  # concatenação
        elif esq in TIPOS_NUMERICOS and dir_ in TIPOS_NUMERICOS:
            if op == "/" and self.eh_zero(nodo["Direita"]):
                self.erro("Divisão por zero.", nodo["Direita"])
            # '/' é sempre divisão real (como no interpretador); int misturado com float vira float
            tipo = "float" if op == "/" or "float" in (esq, dir_) else "int"
            if tipo == "float":
                self.anotar_coercoes(nodo, esq, dir_)
        else:
            self.erro(f"Operador '{op}' não pode ser aplicado a {nome_tipo(esq)} e {nome_tipo(dir_)}.", nodo)
            tipo = TIPO_ERRO
        nodo["TipoInferido"] = tipo
        return tipo

    def eh_zero(self, nodo):
        """Retorna (bool) True se o nodo é o literal numérico zero (0 ou 0.0).

        Só detecta divisão por zero com LITERAL (x / 0, x / 0.0). Com variável (x / y) o valor
        só é conhecido em tempo de execução, então não dá para checar aqui.

        Parâmetros:
            nodo (dict): o divisor.
        """
        return (nodo["TipoNodo"] == "LiteralOuVariavel" and nodo["Tipo"] in ("TOKEN_INT_LITERAL", "TOKEN_FLOAT_LITERAL")
                and float(nodo["Valor"]) == 0)

    def visitar_OperacaoRelacional(self, nodo):
        """Comparações: calcula o tipo (sempre bool) e confere os operandos.

        Regras de tipo:
          STRONGER_THAN (>) / WEAKER_THAN (<): só entre números (int/float, misturados ou não).
          EQUALS_THE_BALANCE (==) / DISCORD (!=): números entre si, ou dois valores do MESMO tipo
          (string com string, bool com bool). Nunca com THE_VOID.
          int comparado com float: o int é anotado em "Coercoes".
          O resultado é sempre bool, mesmo com erro (evita cascata).

        Parâmetros:
            nodo (dict): OperacaoRelacional {"Operador", "Esquerda", "Direita", "Linha", "Coluna"}.

        Retorna:
            str: "bool".

        Exemplo:  vidas STRONGER_THAN "dez"   -> ERRO: '>' exige operandos numéricos
        """
        esq, dir_ = self.visitar(nodo["Esquerda"]), self.visitar(nodo["Direita"])
        op = nodo["Operador"]
        if TIPO_ERRO not in (esq, dir_):
            numericos = esq in TIPOS_NUMERICOS and dir_ in TIPOS_NUMERICOS
            if op in ("STRONGER_THAN", "WEAKER_THAN") and not numericos:
                self.erro(f"Operador {nome_operador(op)} exige operandos numéricos, mas recebeu {nome_tipo(esq)} e {nome_tipo(dir_)}.", nodo)
            elif op in ("EQUALS_THE_BALANCE", "DISCORD") and not numericos and (esq != dir_ or esq == "void"):
                self.erro(f"Não é possível comparar {nome_tipo(esq)} com {nome_tipo(dir_)} usando {nome_operador(op)}.", nodo)
            elif numericos and esq != dir_:
                self.anotar_coercoes(nodo, esq, dir_)
        nodo["TipoInferido"] = "bool"  # o resultado é sempre bool, mesmo com erro nos operandos (evita cascata)
        return "bool"

    def visitar_OperacaoLogica(self, nodo):
        """ALLIANCE/AND (e) e DIVIDED/OR (ou): os dois lados precisam ser bool. O resultado é bool.

        Cada lado é checado separadamente, para a mensagem dizer qual operando está errado.

        Parâmetros:
            nodo (dict): OperacaoLogica {"Operador", "Esquerda", "Direita", "Linha", "Coluna"}.

        Retorna:
            str: "bool".

        Exemplo:  FORCE_FLOW ok = LIGHT ALLIANCE 3;   -> ERRO: o operando da direita é KYBER_CRYSTAL
        """
        op = nodo["Operador"]
        for lado in ("Esquerda", "Direita"):
            tipo = self.visitar(nodo[lado])
            if tipo not in ("bool", TIPO_ERRO):
                self.erro(f"Operador lógico {nome_operador(op)} exige operandos {nome_tipo('bool')}; o operando da {lado.lower()} é {nome_tipo(tipo)}.", nodo[lado])
        nodo["TipoInferido"] = "bool"
        return "bool"


# =============================================================================
# --- 4. GERADOR DE CÓDIGO INTERMEDIÁRIO (TAC: Three-Address Code) ---
# =============================================================================
#
# Papel: traduzir a AST decorada para CÓDIGO DE TRÊS ENDEREÇOS, uma representação linear,
# parecida com assembly, mas ainda independente de máquina. Cada instrução faz UMA operação
# e usa no máximo três "endereços" (variáveis, literais ou temporários).
#
#     FORCE_FLOW d = (a + b) * c;     ->     t1 = a + b
#                                            t2 = t1 * c
#                                            d = t2
#
# Entrada : a AST decorada pelo semântico (+ a tabela de símbolos, para evitar colisão de nomes).
# Saída   : lista de InstrucaoTAC (quádruplas op, dest, arg1, arg2), impressa por formatar_tac.
#           Só roda se não houver nenhum erro.
#
# Decisões de projeto:
#   - PÓS-ORDEM: numa expressão, os filhos são traduzidos antes do pai; o pai usa os
#     operandos que os filhos devolveram. Assim a ordem das instruções respeita a
#     precedência que já está codificada na forma da árvore.
#   - TEMPORÁRIOS t1, t2, ...: cada operação binária guarda seu resultado num temporário
#     NOVO (nunca reaproveitado). Variáveis e literais não geram instrução: são usados direto.
#   - RÓTULOS .L1, .L2, ... e SALTOS: o TAC não tem blocos, então if/else e for viram
#     'ifFalse cond goto rótulo' e 'goto rótulo'. O '.' evita colisão com nomes de funções.
#   - FUNÇÕES: rótulo com o nome da função, corpo e 'return'. Chamadas viram 'param' (um
#     por argumento, da esquerda para a direita) seguidos de 'call f, n'.
#   - COERÇÕES: onde o semântico anotou "Coercoes" (int -> float), emite 't = int2float x'
#     (ou troca o literal 2 por 2.0 direto, sem instrução).
#   - ESCOPOS: como o TAC é plano, uma variável que oculta outra (shadowing) ganha um nome
#     novo (base -> base_1), para não sobrescrever a de fora.
#   - LAYOUT: primeiro o código global, terminado por 'halt'; depois as funções.
#   - Este TAC NÃO é executado (quem executa é o interpretador, sobre a AST). Ele é o ponto
#     de partida de um back-end: otimização, alocação de registradores e geração de código
#     de máquina.

# Cada instrução tem no máximo três endereços: destino, operando 1 e operando 2.
#   operador (+ - * / > < == != and or): dest = arg1 op arg2
#   "="        : dest = arg1                (cópia)
#   "int2float": dest = int2float arg1      (coerção anotada pelo semântico)
#   "param"    : param arg1                 (empilha um argumento)
#   "call"     : dest = call arg1, arg2     (arg1 = função, arg2 = nº de argumentos; dest pode ser None)
#   "return"   : return arg1                (arg1 pode ser None)
#   "label"    : dest:                      (rótulo de função ou de salto)
#   "goto"     : goto dest
#   "ifFalse"  : ifFalse arg1 goto dest     (salta para dest se arg1 for falso)
#   "print"    : print arg1                 (TRANSMIT_HOLO)
#   "halt"     : fim do código global
# A representação interna é uma QUÁDRUPLA (op, dest, arg1, arg2); campos não usados ficam None.
InstrucaoTAC = namedtuple("InstrucaoTAC", ["op", "dest", "arg1", "arg2"])


def formatar_tac(instrucao):
    """Converte uma InstrucaoTAC para o texto legível, no formato da tabela acima.

    Rótulos ficam na margem; as demais instruções são recuadas com 4 espaços.

    Parâmetros:
        instrucao (InstrucaoTAC): a quádrupla (op, dest, arg1, arg2).

    Retorna:
        str: ex.: InstrucaoTAC("+", "t1", "a", "b")         -> "    t1 = a + b"
                  InstrucaoTAC("ifFalse", ".L1", "t1", None) -> "    ifFalse t1 goto .L1"
                  InstrucaoTAC("label", ".L1", None, None)   -> ".L1:"
    """
    op, dest, arg1, arg2 = instrucao
    if op == "label":
        return f"{dest}:"
    recuo = "    "
    if op == "=":
        return f"{recuo}{dest} = {arg1}"
    if op == "int2float":
        return f"{recuo}{dest} = int2float {arg1}"
    if op == "param":
        return f"{recuo}param {arg1}"
    if op == "call":
        chamada = f"call {arg1}, {arg2}"
        return f"{recuo}{dest} = {chamada}" if dest else f"{recuo}{chamada}"
    if op == "return":
        return f"{recuo}return {arg1}" if arg1 is not None else f"{recuo}return"
    if op == "goto":
        return f"{recuo}goto {dest}"
    if op == "ifFalse":
        return f"{recuo}ifFalse {arg1} goto {dest}"
    if op == "print":
        return f"{recuo}print {arg1}"
    if op == "halt":
        return f"{recuo}halt"
    return f"{recuo}{dest} = {arg1} {op} {arg2}"  # operador binário


class GeradorTAC(VisitanteAST):
    """Fase 4: gera o código de três endereços (TAC) a partir da AST decorada.

    Percorre a AST em pós-ordem: os filhos são visitados antes do nó que depende deles.
    Expressões devolvem o OPERANDO onde o resultado ficou (nome, literal ou temporário);
    comandos devolvem None. As instruções vão para a lista self.instrucoes.

    Atributos:
        instrucoes (list[InstrucaoTAC]): o código gerado, em ordem.
        contador_temp (int): último número usado em t1, t2, ...
        contador_rotulo (int): último número usado em .L1, .L2, ...
        escopos (list[dict[str, str]]): pilha que traduz o nome no código-fonte para o nome
            usado no TAC (diferente quando há shadowing: base -> base_1).
        nomes_usados (set[str]): todos os nomes declarados pelo usuário, para que
            temporários e renomeações nunca colidam com eles.

    Uso:
        gerador = GeradorTAC(tabela_simbolos)
        gerador.gerar(ast)
        gerador.imprimir()
    """

    def __init__(self, tabela=None):
        """Prepara um gerador vazio.

        Parâmetros:
            tabela (TabelaSimbolos | None): tabela do semântico; usada só para coletar os
                nomes do usuário (todos os escopos do histórico) em nomes_usados.
        """
        self.instrucoes = []
        self.contador_temp = 0
        self.contador_rotulo = 0
        self.escopos = [{}]  # pilha: nome no código-fonte -> nome usado no TAC
        # Nomes que o usuário usou: temporários e variáveis renomeadas não podem colidir com eles
        self.nomes_usados = set()
        if tabela:
            for escopo in tabela.historico:
                self.nomes_usados.update(escopo.simbolos)
        # Informações para o back-end (GeradorMIPS). O texto do TAC não muda por causa delas.
        #   tipos:   (função, nome no TAC) -> tipo interno ("int", "float", "string", "bool");
        #            função = None para o código global. É o que diz ao MIPS se 't1 = a + b'
        #            é soma de inteiros (add), de floats (add.s) ou concatenação de strings.
        #   funcoes: nome -> {"parametros": [nomes no TAC, em ordem], "retorno": tipo}
        self.tabela = tabela
        self.tipos = {}
        self.funcoes = {}
        self.funcao_atual = None  # None = código global; senão, o nome da função sendo gerada

    def gerar(self, ast):
        """Ponto de entrada: gera o TAC do programa inteiro.

        Parâmetros:
            ast (dict): o nodo Programa já decorado pelo semântico.

        Retorna:
            list[InstrucaoTAC]: as instruções geradas.
        """
        self.visitar(ast)
        return self.instrucoes

    def texto(self):
        """Retorna (str) todo o TAC formatado, uma instrução por linha."""
        return "\n".join(formatar_tac(i) for i in self.instrucoes)

    def imprimir(self):
        """Imprime o cabeçalho "--- Código Intermediário (TAC) ---" e o TAC formatado."""
        print("\n--- Código Intermediário (TAC) ---")
        print(self.texto())

    # --- Utilitários: emissão, temporários, rótulos e escopos ---

    def emitir(self, op, dest=None, arg1=None, arg2=None):
        """Acrescenta uma instrução ao final do código.

        Parâmetros:
            op (str): operação ("+", "=", "param", "call", "ifFalse", "label"...).
            dest (str | None): destino (variável/temporário) ou rótulo alvo.
            arg1, arg2 (str | int | None): operandos (o significado depende de op; ver a tabela acima).
        """
        self.instrucoes.append(InstrucaoTAC(op, dest, arg1, arg2))

    def novo_temp(self):
        """Retorna (str) um temporário novo: "t1", "t2", ... (nunca reaproveitado).

        Pula nomes que o usuário já usou: se o programa tem uma variável 't1', o primeiro
        temporário vira 't2'.
        """
        while True:
            self.contador_temp += 1
            nome = f"t{self.contador_temp}"
            if nome not in self.nomes_usados:  # pula 't1' se o usuário já tiver uma variável 't1'
                return nome

    def anotar_tipo(self, nome, tipo):
        """Guarda o tipo de um nome do TAC (variável, parâmetro ou temporário) para o back-end.

        Parâmetros:
            nome (str): o nome no TAC (ex.: "t3", "base_1").
            tipo (str | None): tipo interno; None vira "int" (não acontece após o semântico).
        """
        self.tipos[(self.funcao_atual, nome)] = tipo or "int"

    def novo_rotulo(self):
        """Retorna (str) um rótulo de salto novo: ".L1", ".L2", ..."""
        self.contador_rotulo += 1
        return f".L{self.contador_rotulo}"  # o '.' impede colisão com nomes de funções

    def entrar_escopo(self):
        """Abre um escopo de nomes (bloco de função, if/else ou for)."""
        self.escopos.append({})

    def sair_escopo(self):
        """Fecha o escopo de nomes atual: os nomes declarados nele deixam de valer."""
        self.escopos.pop()

    def declarar(self, nome):
        """Registra uma variável/parâmetro no escopo atual e devolve o nome que ela terá no TAC.

        O TAC é uma lista plana, sem blocos: se o nome oculta (shadowing) outro visível,
        a nova variável recebe um nome único para não sobrescrever a de fora.

        Parâmetros:
            nome (str): o nome no código-fonte.

        Retorna:
            str: o próprio nome, ou nome_1, nome_2... se houver shadowing.

        Exemplo (testes/semantico_valido.txt):
            FORCE_FLOW base = 10;  ...  { FORCE_FLOW base = 99; }   ->   base = 10  ...  base_1 = 99
        """
        nome_tac = nome
        if any(nome in escopo for escopo in self.escopos):
            n = 1
            while f"{nome}_{n}" in self.nomes_usados:
                n += 1
            nome_tac = f"{nome}_{n}"
            self.nomes_usados.add(nome_tac)
        self.escopos[-1][nome] = nome_tac
        return nome_tac

    def resolver(self, nome):
        """Traduz o nome usado no código para o nome no TAC (do escopo mais interno para fora).

        Parâmetros:
            nome (str): nome de variável/parâmetro no código-fonte.

        Retorna:
            str: o nome no TAC (ex.: "base_1" dentro do bloco com shadowing). Um nome que
            não está em nenhum escopo volta sem mudança (não acontece em programas que
            passaram no semântico, pois todo nome usado foi declarado antes).
        """
        for escopo in reversed(self.escopos):
            if nome in escopo:
                return escopo[nome]
        return nome

    def converter(self, nodo, chave, operando):
        """Aplica a coerção int -> float que o analisador semântico anotou em nodo["Coercoes"][chave].

        TAC gerado:
          - sem anotação: nada (devolve o operando como veio);
          - operando é literal inteiro: nada, só troca 2 por 2.0;
          - caso contrário:   tN = int2float operando

        Parâmetros:
            nodo (dict): nodo que pode ter a chave "Coercoes" (operação, comando ou chamada).
            chave (str): qual valor converter: "Esquerda", "Direita", "Valor" ou "Argumento N".
            operando (str): onde o valor está (variável, literal ou temporário).

        Retorna:
            str: o operando já convertido (pode ser um temporário novo).
        """
        if nodo.get("Coercoes", {}).get(chave) != "int -> float":
            return operando
        if re.fullmatch(r"\d+", operando):
            return str(float(operando))  # literal inteiro vira literal float: 2 -> 2.0
        temp = self.novo_temp()
        self.anotar_tipo(temp, "float")
        self.emitir("int2float", temp, operando)
        return temp

    def gerar_bloco(self, comandos):
        """Gera o TAC de uma lista de comandos, em ordem.

        Uma chamada de função usada como COMANDO (ex.: 'anunciar("fim");') é tratada à parte:
        ninguém lê o retorno, então não se cria temporário ('call anunciar, 1', sem 't = ').

        Parâmetros:
            comandos (list[dict]): os comandos do bloco.
        """
        for comando in comandos:
            if comando["TipoNodo"] == "ChamadaFuncaoUsuario":
                self.gerar_chamada(comando, usa_valor=False)  # chamada solta: ninguém lê o retorno
            else:
                self.visitar(comando)

    # --- Programa e funções ---

    def visitar_Programa(self, nodo):
        """Gera o programa: código global primeiro, terminado por 'halt'; as funções vêm depois.

        Assim a execução nunca "cai" dentro do corpo de uma função.

        TAC gerado:
            <comandos globais, na ordem do código>
            halt
            <função 1>
            <função 2> ...

        Parâmetros:
            nodo (dict): {"TipoNodo": "Programa", "Corpo": [...]}
        """
        funcoes = [c for c in nodo["Corpo"] if c["TipoNodo"] == "DeclaracaoFuncao"]
        globais = [c for c in nodo["Corpo"] if c["TipoNodo"] != "DeclaracaoFuncao"]
        self.gerar_bloco(globais)
        self.emitir("halt")
        for funcao in funcoes:
            self.visitar(funcao)

    def visitar_DeclaracaoFuncao(self, nodo):
        """COUNCIL_ORDER [TIPO] f(params) { corpo }

        TAC gerado:
            f:
                <corpo>
                return          (só se a última instrução do corpo ainda não for um return)

        Os parâmetros são declarados num escopo novo; o TAC não diz COMO eles chegam
        (pilha, registradores...): isso é decisão do back-end.

        Exemplo (testes/tac_funcoes.txt):
            COUNCIL_ORDER KYBER_CRYSTAL soma(KYBER_CRYSTAL a, KYBER_CRYSTAL b) { BECOME_ONE a + b; }
            ->  soma:
                    t4 = a + b
                    return t4

        Parâmetros:
            nodo (dict): DeclaracaoFuncao.
        """
        self.emitir("label", nodo["Nome"])
        self.funcao_atual = nodo["Nome"]
        self.entrar_escopo()
        nomes_parametros = []
        for parametro in nodo["Parametros"]:
            nome_tac = self.declarar(parametro["Nome"])
            self.anotar_tipo(nome_tac, TIPOS_DA_LINGUAGEM.get(parametro["Tipo"]))
            nomes_parametros.append(nome_tac)
        # Tipo de retorno: o da tabela de símbolos (inclui o inferido pelo primeiro BECOME_ONE)
        simbolo = self.tabela.historico[0].simbolos.get(nodo["Nome"]) if self.tabela else None
        retorno = (simbolo.tipo_retorno if simbolo else None) or TIPOS_DA_LINGUAGEM.get(nodo.get("TipoRetorno"), "void")
        self.funcoes[nodo["Nome"]] = {"parametros": nomes_parametros, "retorno": retorno}
        self.gerar_bloco(nodo["Bloco"])
        self.sair_escopo()
        self.funcao_atual = None
        # Se o corpo termina num if, a última instrução é um rótulo: o caminho que pula o if
        # precisa de um 'return' para não seguir para a função de baixo
        if not self.instrucoes or self.instrucoes[-1].op != "return":
            self.emitir("return")  # return implícito (função sem BECOME_ONE no final)

    def visitar_Retorno(self, nodo):
        """BECOME_ONE <expr>;

        TAC gerado:
            <código da expressão>
            [tN = int2float v]      (se a função é BALANCE e o valor é int)
            return v

        Parâmetros:
            nodo (dict): Retorno {"Valor", ...}.
        """
        valor = self.visitar(nodo["Valor"])
        valor = self.converter(nodo, "Valor", valor)
        self.emitir("return", arg1=valor)

    def gerar_chamada(self, nodo, usa_valor):
        """Gera o TAC de uma chamada de função do usuário.

        Como no slide da aula 12: cada argumento é avaliado, da esquerda para a direita,
        e logo emitido com 'param'. Depois vem o 'call' com o nº de argumentos.

        TAC gerado (f(e1, e2)):
            <código de e1>
            param v1
            <código de e2>
            param v2
            tN = call f, 2        (ou só 'call f, 2' se usa_valor=False)

        Chamada aninhada, soma(x, soma(1, 2)) em testes/tac_funcoes.txt:
            param x               <- 1º argumento da externa: é variável, não gera código
            param 1               <- estas 3 linhas são a chamada interna inteira,
            param 2               <- ou seja, o "código de e2" da chamada externa
            t2 = call soma, 2     <-
            param t2              <- 2º argumento da externa
            t3 = call soma, 2
        Funciona porque 'call f, n' consome os n 'param' MAIS RECENTES (como numa pilha):
        a chamada interna usa 1 e 2, e sobram x e t2 para a externa.

        Parâmetros:
            nodo (dict): ChamadaFuncaoUsuario {"Nome", "Argumentos", ...}.
            usa_valor (bool): True quando a chamada está numa expressão (o retorno vai para um
                temporário); False quando é um comando solto.

        Retorna:
            str | None: o temporário com o retorno, ou None se usa_valor=False.
        """
        for i, arg in enumerate(nodo["Argumentos"], start=1):
            valor = self.visitar(arg)
            valor = self.converter(nodo, f"Argumento {i}", valor)
            self.emitir("param", arg1=valor)
        destino = self.novo_temp() if usa_valor else None
        if destino:
            self.anotar_tipo(destino, nodo.get("TipoInferido"))
        self.emitir("call", destino, nodo["Nome"], len(nodo["Argumentos"]))
        return destino

    def visitar_ChamadaFuncaoUsuario(self, nodo):
        """Chamada de função dentro de uma expressão: o retorno vai para um temporário.

        Parâmetros:
            nodo (dict): ChamadaFuncaoUsuario.

        Retorna:
            str: o temporário com o valor de retorno (ex.: "t1" em 't1 = call fatorial, 1').
        """
        return self.gerar_chamada(nodo, usa_valor=True)

    # --- Comandos ---

    def visitar_DeclaracaoVariavel(self, nodo):
        """FORCE_FLOW x = <expr>;

        TAC gerado:
            <código da expressão>
            [tN = int2float v]       (se o semântico anotou coerção)
            x = v                    (x pode virar x_1 se houver shadowing)

        Exemplo:  FORCE_FLOW d = (a + b) * c;   ->   t1 = a + b ; t2 = t1 * c ; d = t2

        Parâmetros:
            nodo (dict): DeclaracaoVariavel {"Variavel", "Valor", ...}.
        """
        valor = self.visitar(nodo["Valor"])  # antes de declarar: 'FORCE_FLOW x = x;' usa o x de fora
        valor = self.converter(nodo, "Valor", valor)
        nome_tac = self.declarar(nodo["Variavel"])
        # O tipo da variável é o do valor inicial (ou float, se o semântico anotou coerção)
        tipo = "float" if "Valor" in nodo.get("Coercoes", {}) else nodo["Valor"].get("TipoInferido")
        self.anotar_tipo(nome_tac, tipo)
        self.emitir("=", nome_tac, valor)

    def visitar_Atribuicao(self, nodo):
        """x = <expr>;

        TAC gerado:
            <código da expressão>
            [tN = int2float v]       (ex.: total = base, com total BALANCE e base KYBER_CRYSTAL)
            x = v                    (x é o nome no TAC da variável visível, via resolver)

        Parâmetros:
            nodo (dict): Atribuicao {"Variavel", "Valor", ...}.
        """
        valor = self.visitar(nodo["Valor"])
        valor = self.converter(nodo, "Valor", valor)
        self.emitir("=", self.resolver(nodo["Variavel"]), valor)

    def visitar_ChamadaFuncao(self, nodo):
        """TRANSMIT_HOLO(expr);

        TAC gerado:
            <código da expressão>
            print v

        Parâmetros:
            nodo (dict): ChamadaFuncao {"Argumento", ...}.
        """
        valor = self.visitar(nodo["Argumento"])
        self.emitir("print", arg1=valor)

    def visitar_CondicionalIf(self, nodo):
        """TRUST_THE_FORCE (cond) { A } [FEEL_THE_DARK_SIDE { B }]

        TAC gerado, sem else:           com else:
            <código de cond>                <código de cond>
            ifFalse c goto .Lfim            ifFalse c goto .Lelse
            <A>                             <A>
          .Lfim:                            goto .Lfim       (quem fez o if pula o else)
                                          .Lelse:
                                            <B>
                                          .Lfim:

        Exemplo (testes/tac_controle.txt):
            TRUST_THE_FORCE (n STRONGER_THAN 2) {...} FEEL_THE_DARK_SIDE {...}
            ->  t1 = n > 2 ; ifFalse t1 goto .L1 ; print n ; goto .L2 ; .L1: ; print 0 ; .L2:

        Parâmetros:
            nodo (dict): CondicionalIf {"Condicao", "BlocoIf", "BlocoElse", ...}.
        """
        condicao = self.visitar(nodo["Condicao"])
        tem_else = nodo["BlocoElse"] is not None
        rotulo_else = self.novo_rotulo() if tem_else else None
        rotulo_fim = self.novo_rotulo()
        # Condição falsa: salta para o else (se houver) ou direto para o fim
        self.emitir("ifFalse", rotulo_else or rotulo_fim, condicao)

        self.entrar_escopo()
        self.gerar_bloco(nodo["BlocoIf"])
        self.sair_escopo()

        if tem_else:
            self.emitir("goto", rotulo_fim)  # quem executou o if pula o else
            self.emitir("label", rotulo_else)
            self.entrar_escopo()
            self.gerar_bloco(nodo["BlocoElse"])
            self.sair_escopo()
        self.emitir("label", rotulo_fim)

    def visitar_LacoFor(self, nodo):
        """TRAINING_ROUTINE (init; cond; passo) { corpo }

        TAC gerado:
            <init>                       (executa uma vez)
          .Lini:
            <código de cond>             (reavaliada a cada volta)
            ifFalse c goto .Lfim
            <corpo>
            <passo>
            goto .Lini
          .Lfim:

        Exemplo (testes/tac_controle.txt):
            TRAINING_ROUTINE (FORCE_FLOW i = 0; i WEAKER_THAN n; i = i + 1) { TRANSMIT_HOLO(i); }
            ->  i = 0 ; .L3: ; t2 = i < n ; ifFalse t2 goto .L4 ; print i ;
                t3 = i + 1 ; i = t3 ; goto .L3 ; .L4:

        Parâmetros:
            nodo (dict): LacoFor {"Inicializacao", "Condicao", "Atualizacao", "Bloco", ...}.
        """
        rotulo_ini = self.novo_rotulo()
        rotulo_fim = self.novo_rotulo()
        self.entrar_escopo()  # cabeçalho: a variável de controle vive aqui
        self.visitar(nodo["Inicializacao"])
        # O rótulo vem DEPOIS da inicialização e ANTES da condição: o goto do fim do corpo
        # volta para reavaliar a condição, sem reinicializar a variável
        self.emitir("label", rotulo_ini)
        condicao = self.visitar(nodo["Condicao"])
        self.emitir("ifFalse", rotulo_fim, condicao)
        self.entrar_escopo()
        self.gerar_bloco(nodo["Bloco"])
        self.sair_escopo()
        self.visitar(nodo["Atualizacao"])
        self.emitir("goto", rotulo_ini)
        self.emitir("label", rotulo_fim)
        self.sair_escopo()

    # --- Expressões ---

    def visitar_LiteralOuVariavel(self, nodo):
        """Folha da expressão: NÃO gera instrução; devolve o próprio operando.

        Parâmetros:
            nodo (dict): LiteralOuVariavel {"Tipo", "Valor", ...}.

        Retorna:
            str: o nome da variável no TAC (via resolver) ou o literal como está no código
            (ex.: "5", "2.5", '"Yoda"' com as aspas, "LIGHT").
        """
        if nodo["Tipo"] == "TOKEN_IDENTIFIER":
            return self.resolver(nodo["Valor"])
        return nodo["Valor"]  # literal (inteiro, float, string com aspas, LIGHT/DARK): é a própria folha

    def gerar_binaria(self, nodo):
        """Operação binária (matemática, relacional ou lógica): o coração da pós-ordem.

        Pós-ordem: esquerda, direita e só então a operação, que ganha um temporário novo.
        Os operadores por extenso viram símbolos: STRONGER_THAN -> '>', ALLIANCE -> 'and'...

        TAC gerado (e1 op e2):
            <código de e1>
            <código de e2>
            [tA = int2float v1]      (coerções anotadas pelo semântico)
            [tB = int2float v2]
            tN = v1 op v2

        Exemplo: (a + b) * c
            visita '*': visita esquerda '+': a -> "a", b -> "b", emite  t1 = a + b
                        visita direita: c -> "c"
                        emite  t2 = t1 * c          e devolve "t2"

        Parâmetros:
            nodo (dict): OperacaoMatematica, OperacaoRelacional ou OperacaoLogica.

        Retorna:
            str: o temporário com o resultado.
        """
        esquerda = self.visitar(nodo["Esquerda"])
        direita = self.visitar(nodo["Direita"])
        esquerda = self.converter(nodo, "Esquerda", esquerda)
        direita = self.converter(nodo, "Direita", direita)
        temp = self.novo_temp()
        self.anotar_tipo(temp, nodo.get("TipoInferido"))
        operador = OPERADORES_SIMBOLO.get(nodo["Operador"], nodo["Operador"])
        self.emitir(operador, temp, esquerda, direita)
        return temp

    # Os três tipos de operação binária geram TAC do mesmo jeito: o Visitor despacha
    # visitar_OperacaoMatematica/Relacional/Logica para o mesmo método
    visitar_OperacaoMatematica = gerar_binaria
    visitar_OperacaoRelacional = gerar_binaria
    visitar_OperacaoLogica = gerar_binaria


# =============================================================================
# --- 4.1 GERADOR DE CÓDIGO FINAL (ASSEMBLY MIPS) ---
# =============================================================================
#
# Papel: traduzir o TAC para ASSEMBLY MIPS, a linguagem de uma máquina real (o processador
# MIPS de 32 bits). O arquivo .asm gerado roda no simulador MARS.
#
#     TAC                    MIPS
#     t1 = a + b      ->     lw   $t0, var_a        # carrega a da memória
#                            lw   $t1, var_b        # carrega b
#                            add  $t2, $t0, $t1     # soma nos registradores
#                            sw   $t2, var_t1       # guarda o resultado em t1
#
# Entrada : a lista de instruções TAC + os tipos anotados pelo GeradorTAC (tipos, funcoes).
# Saída   : o texto do programa .asm (seções .data e .text).
#
# Decisões de projeto:
#   - GERAÇÃO SIMPLES, UMA INSTRUÇÃO TAC POR VEZ (o "gerador de código simples" do livro do
#     Dragão): todo nome do TAC (variável ou temporário) mora na MEMÓRIA. Cada instrução
#     carrega os operandos em registradores, faz a operação e guarda o resultado de volta.
#     Não há alocação de registradores entre instruções, então o código é longo, mas é
#     fácil de conferir linha a linha contra o TAC.
#   - ONDE CADA NOME MORA:
#       * nomes do código global -> rótulos na seção .data (var_x: .word 0);
#       * parâmetros, variáveis e temporários de uma função -> no REGISTRO DE ATIVAÇÃO
#         (frame) da função, na pilha, endereçados por $fp. Cada chamada ganha o seu frame,
#         por isso a recursão funciona (cada fatorial(n) tem o próprio n).
#   - TIPOS: o TAC não guarda tipos, mas o MIPS precisa deles: int e bool usam os
#     registradores inteiros ($t0...) e instruções como add/slt; float usa o coprocessador
#     de ponto flutuante ($f0...) e instruções .s (add.s, c.lt.s); string é o ENDEREÇO do
#     texto na memória. Os tipos vêm do GeradorTAC (que os tirou do semântico).
#     Cada valor ocupa 4 bytes (int de 32 bits, float de precisão simples, endereço ou 0/1).
#   - CHAMADA DE FUNÇÃO (convenção própria, simples de seguir):
#       'param v'   -> empilha v ($sp desce 4 bytes);
#       'call f, n' -> jal fn_f; ao voltar, desempilha os n argumentos; o retorno vem em $v0;
#       na entrada da função (prólogo) ela salva $ra e $fp, aponta $fp para o frame e reserva
#       espaço para as locais; 'return' coloca o valor em $v0 e salta para o epílogo, que
#       restaura $fp/$ra e volta com jr $ra.
#     Layout do frame (endereços crescem para cima):
#         $fp + 8 + 4*(n-i)   parâmetro i (de 1 a n): o último empilhado fica mais perto
#         $fp + 4             $ra salvo (endereço de retorno)
#         $fp + 0             $fp antigo (frame de quem chamou)
#         $fp - 4, -8, ...    variáveis locais e temporários da função
#   - NOMES: variáveis viram var_<nome>, funções fn_<nome> e rótulos .L1 viram L1, para
#     nunca colidir com nomes de registradores ou instruções do MIPS.
#   - TRANSMIT_HOLO: usa as chamadas de sistema (syscall) do MARS: 1 imprime int, 2 float,
#     4 string, 11 um caractere (o '\n'). bool é impresso como True/False, igual ao interpretador.
#   - STRINGS: '+' e '=='/'!=' entre strings chamam duas sub-rotinas pequenas, geradas no
#     final do arquivo só quando usadas: _concat (aloca memória com sbrk e copia os textos)
#     e _str_iguais (compara byte a byte).
#   - Limitações: float é de precisão simples (o interpretador usa double, então números
#     com muitas casas podem ser impressos diferentes); não há verificação de divisão por zero
#     nem de estouro de pilha em tempo de execução.

# Operador relacional do TAC -> pseudo-instrução MIPS que grava 1/0 num registrador inteiro
COMPARACOES_INT = {"<": "slt", ">": "sgt", "==": "seq", "!=": "sne"}
# Operador aritmético do TAC -> instrução MIPS (int e float)
ARITMETICA_INT = {"+": "add", "-": "sub", "*": "mul"}
ARITMETICA_FLOAT = {"+": "add.s", "-": "sub.s", "*": "mul.s", "/": "div.s"}


class GeradorMIPS:
    """Fase 4.1: traduz o TAC (com os tipos anotados pelo GeradorTAC) para assembly MIPS.

    Atributos:
        tac (list[InstrucaoTAC]): o código intermediário.
        tipos (dict): (função, nome) -> tipo, vindo do GeradorTAC.
        funcoes (dict): nome -> {"parametros": [...], "retorno": tipo}, vindo do GeradorTAC.
        dados (list[str]): linhas da seção .data.
        texto (list[str]): linhas da seção .text.
        funcao_atual (str | None): função sendo traduzida (None = código global).
        deslocamentos (dict[str, int]): nome -> deslocamento em relação a $fp, na função atual.
        constantes_float / constantes_string (dict): literal -> rótulo na seção .data.
        usa_concat / usa_comparacao_string (bool): quais sub-rotinas de string incluir.

    Uso:
        mips = GeradorMIPS(gerador_tac)
        texto = mips.gerar()
    """

    def __init__(self, gerador_tac):
        """Parâmetros:
            gerador_tac (GeradorTAC): o gerador que já rodou (fornece instrucoes, tipos e funcoes).
        """
        self.tac = gerador_tac.instrucoes
        self.tipos = gerador_tac.tipos
        self.funcoes = gerador_tac.funcoes
        self.dados = []
        self.texto = []
        self.funcao_atual = None
        self.deslocamentos = {}
        self.constantes_float = {}
        self.constantes_string = {}
        self.contador_rotulo = 0
        self.usa_concat = False
        self.usa_comparacao_string = False

    # --- Saída ---

    def gerar(self):
        """Traduz o TAC inteiro e devolve (str) o programa .asm completo."""
        # Variáveis e temporários do código global: um .word (4 bytes) cada, na seção .data
        for (funcao, nome), tipo in self.tipos.items():
            if funcao is None:
                self.dados.append(f"{'var_' + nome + ':':<16} .word 0       # {nome} ({tipo})")

        self.texto.append(".globl main")
        self.texto.append("main:")
        for instrucao in self.tac:
            self.comentario(instrucao)
            self.traduzir(instrucao)
        if self.funcao_atual:
            self.epilogo()
        self.sub_rotinas()

        linhas = ["# Gerado pelo compilador JediLang a partir do TAC. Rode no simulador MARS.", "", ".data"]
        linhas += ["    " + d for d in self.dados]
        linhas += ['    _texto_true:  .asciiz "True"', '    _texto_false: .asciiz "False"', "", ".text"]
        linhas += self.texto
        return "\n".join(linhas) + "\n"

    def emitir(self, instrucao):
        """Acrescenta uma instrução MIPS (recuada) à seção .text."""
        self.texto.append("    " + instrucao)

    def rotulo(self, nome):
        """Acrescenta um rótulo (na margem) à seção .text."""
        self.texto.append(f"{nome}:")

    def comentario(self, instrucao):
        """Escreve a instrução TAC como comentário, para ver o que cada trecho MIPS faz."""
        if instrucao.op != "label":
            self.texto.append(f"                                    # TAC: {formatar_tac(instrucao).strip()}")

    def novo_rotulo_interno(self):
        """Rótulo para saltos que o próprio MIPS precisa (ex.: comparar floats): _m1, _m2..."""
        self.contador_rotulo += 1
        return f"_m{self.contador_rotulo}"

    # --- Operandos: literais, tipos e endereços ---

    def tipo_de(self, operando):
        """Retorna (str) o tipo de um operando do TAC: pelo formato, se for literal; senão, pela anotação."""
        texto = str(operando)
        if texto.startswith('"'):
            return "string"
        if texto in ("LIGHT", "DARK"):
            return "bool"
        if re.fullmatch(r"-?\d+", texto):
            return "int"
        if re.fullmatch(r"-?\d+\.\d*", texto):
            return "float"
        return self.tipos.get((self.funcao_atual, texto)) or self.tipos.get((None, texto), "int")

    def endereco(self, nome):
        """Retorna (str) onde a variável/temporário mora: 'off($fp)' na função, 'var_x' no global."""
        if self.funcao_atual and nome in self.deslocamentos:
            return f"{self.deslocamentos[nome]}($fp)"
        return f"var_{nome}"

    def rotulo_float(self, literal):
        """Rótulo (str) de uma constante float na seção .data (o MIPS não tem 'li' para float)."""
        if literal not in self.constantes_float:
            rotulo = f"_float{len(self.constantes_float) + 1}"
            self.constantes_float[literal] = rotulo
            self.dados.append(f"{rotulo}: .float {literal}")
        return self.constantes_float[literal]

    def rotulo_string(self, literal):
        """Rótulo (str) de um texto literal na seção .data (.asciiz = texto terminado em byte 0)."""
        if literal not in self.constantes_string:
            rotulo = f"_texto{len(self.constantes_string) + 1}"
            self.constantes_string[literal] = rotulo
            self.dados.append(f"{rotulo}: .asciiz {literal}")
        return self.constantes_string[literal]

    def carregar(self, operando, registrador):
        """Coloca o valor de 4 bytes do operando num registrador INTEIRO ($t0, $a0, $v0...).

        Serve para int, bool, string (endereço) e também para COPIAR um float (os 4 bytes
        viajam iguais; só as contas de float precisam do coprocessador).
        """
        texto = str(operando)
        tipo = self.tipo_de(texto)
        if texto in ("LIGHT", "DARK"):
            self.emitir(f"li   {registrador}, {1 if texto == 'LIGHT' else 0}")
        elif tipo == "int" and re.fullmatch(r"-?\d+", texto):
            self.emitir(f"li   {registrador}, {texto}")
        elif tipo == "float" and re.fullmatch(r"-?\d+\.\d*", texto):
            self.emitir(f"lw   {registrador}, {self.rotulo_float(texto)}")
        elif texto.startswith('"'):
            self.emitir(f"la   {registrador}, {self.rotulo_string(texto)}")
        else:
            self.emitir(f"lw   {registrador}, {self.endereco(texto)}")

    def carregar_float(self, operando, registrador):
        """Coloca um valor float num registrador do coprocessador ($f0, $f2...)."""
        texto = str(operando)
        if re.fullmatch(r"-?\d+\.\d*", texto):
            self.emitir(f"l.s  {registrador}, {self.rotulo_float(texto)}")
        else:
            self.emitir(f"l.s  {registrador}, {self.endereco(texto)}")

    def guardar(self, registrador, nome):
        """Grava um registrador inteiro na variável/temporário do TAC."""
        self.emitir(f"sw   {registrador}, {self.endereco(nome)}")

    # --- Funções: prólogo e epílogo ---

    def prologo(self, nome):
        """Início de uma função: monta o frame (salva $ra e $fp e reserva as locais).

        Também calcula o deslocamento (em relação a $fp) de cada parâmetro e local.
        """
        self.funcao_atual = nome
        parametros = self.funcoes.get(nome, {}).get("parametros", [])
        n = len(parametros)
        self.deslocamentos = {p: 8 + 4 * (n - i) for i, p in enumerate(parametros, start=1)}
        locais = [nm for (funcao, nm) in self.tipos if funcao == nome and nm not in self.deslocamentos]
        for i, local in enumerate(locais, start=1):
            self.deslocamentos[local] = -4 * i

        self.texto.append("")
        self.rotulo(f"fn_{nome}")
        self.emitir("addi $sp, $sp, -8                # prólogo: espaço para $ra e $fp")
        self.emitir("sw   $ra, 4($sp)                 # salva o endereço de retorno")
        self.emitir("sw   $fp, 0($sp)                 # salva o frame de quem chamou")
        self.emitir("move $fp, $sp                    # $fp aponta para o frame desta chamada")
        if locais:
            self.emitir(f"addi $sp, $sp, -{4 * len(locais):<4}            # espaço para {len(locais)} local(is): {', '.join(locais)}")

    def epilogo(self):
        """Fim de uma função: desfaz o frame e volta para quem chamou."""
        self.rotulo(f"fn_{self.funcao_atual}_fim")
        self.emitir("move $sp, $fp                    # epílogo: descarta as locais")
        self.emitir("lw   $fp, 0($sp)                 # restaura o frame de quem chamou")
        self.emitir("lw   $ra, 4($sp)                 # restaura o endereço de retorno")
        self.emitir("addi $sp, $sp, 8")
        self.emitir("jr   $ra                         # volta para quem chamou")

    # --- Tradução de cada instrução TAC ---

    def traduzir(self, instrucao):
        """Gera o MIPS de UMA instrução TAC (op, dest, arg1, arg2)."""
        op, dest, arg1, arg2 = instrucao

        if op == "label":
            if str(dest).startswith(".L"):
                self.rotulo(dest[1:])  # .L1 -> L1
            else:  # rótulo de função: fecha a anterior e abre o frame da nova
                if self.funcao_atual:
                    self.epilogo()
                self.prologo(dest)

        elif op == "=":  # cópia: serve para qualquer tipo (são só 4 bytes)
            self.carregar(arg1, "$t0")
            self.guardar("$t0", dest)

        elif op == "int2float":
            self.carregar(arg1, "$t0")
            self.emitir("mtc1 $t0, $f0                    # move os bits do int para o coprocessador")
            self.emitir("cvt.s.w $f0, $f0                 # converte int (word) -> float (single)")
            self.emitir(f"s.s  $f0, {self.endereco(dest)}")

        elif op in ("+", "-", "*", "/"):
            self.traduzir_aritmetica(op, dest, arg1, arg2)

        elif op in ("<", ">", "==", "!="):
            self.traduzir_comparacao(op, dest, arg1, arg2)

        elif op in ("and", "or"):  # bool é 0/1, então o and/or bit a bit dá o resultado lógico
            self.carregar(arg1, "$t0")
            self.carregar(arg2, "$t1")
            self.emitir(f"{op:<4} $t2, $t0, $t1")
            self.guardar("$t2", dest)

        elif op == "param":  # empilha o argumento
            self.carregar(arg1, "$t0")
            self.emitir("addi $sp, $sp, -4")
            self.emitir("sw   $t0, 0($sp)")

        elif op == "call":
            self.emitir(f"jal  fn_{arg1}")
            if arg2:
                self.emitir(f"addi $sp, $sp, {4 * arg2:<4}             # desempilha os {arg2} argumento(s)")
            if dest:
                self.guardar("$v0", dest)  # o valor de retorno chega em $v0

        elif op == "return":
            if arg1 is not None:
                self.carregar(arg1, "$v0")
            self.emitir(f"j    fn_{self.funcao_atual}_fim")

        elif op == "goto":
            self.emitir(f"j    {dest[1:]}")

        elif op == "ifFalse":  # bool falso = 0
            self.carregar(arg1, "$t0")
            self.emitir(f"beq  $t0, $zero, {dest[1:]}")

        elif op == "print":
            self.traduzir_print(arg1)

        elif op == "halt":
            self.emitir("li   $v0, 10                     # syscall 10: encerra o programa")
            self.emitir("syscall")

    def traduzir_aritmetica(self, op, dest, arg1, arg2):
        """+ - * / : int (add/sub/mul), float (add.s...) ou concatenação de strings (+)."""
        tipo = self.tipo_de(dest)
        if tipo == "string":
            self.usa_concat = True
            self.carregar(arg1, "$a0")
            self.carregar(arg2, "$a1")
            self.emitir("jal  _concat                     # $v0 = endereço do texto novo")
            self.guardar("$v0", dest)
        elif tipo == "float":
            self.carregar_float(arg1, "$f0")
            self.carregar_float(arg2, "$f2")
            self.emitir(f"{ARITMETICA_FLOAT[op]:<6} $f4, $f0, $f2")
            self.emitir(f"s.s  $f4, {self.endereco(dest)}")
        else:
            self.carregar(arg1, "$t0")
            self.carregar(arg2, "$t1")
            self.emitir(f"{ARITMETICA_INT[op]:<4} $t2, $t0, $t1")
            self.guardar("$t2", dest)

    def traduzir_comparacao(self, op, dest, arg1, arg2):
        """< > == != : o resultado (bool) é 1 ou 0 num registrador inteiro."""
        tipos = (self.tipo_de(arg1), self.tipo_de(arg2))
        if "string" in tipos:  # só == e != chegam aqui (o semântico garante)
            self.usa_comparacao_string = True
            self.carregar(arg1, "$a0")
            self.carregar(arg2, "$a1")
            self.emitir("jal  _str_iguais                 # $v0 = 1 se os textos são iguais")
            if op == "!=":
                self.emitir("xori $v0, $v0, 1                 # inverte: 1 se diferentes")
            self.guardar("$v0", dest)
        elif "float" in tipos:
            # O coprocessador só tem 'menor que' e 'igual': '>' vira '<' com os lados trocados.
            # A comparação liga uma flag; bc1t/bc1f saltam conforme a flag.
            self.carregar_float(arg1, "$f0")
            self.carregar_float(arg2, "$f2")
            if op == "<":
                self.emitir("c.lt.s $f0, $f2")
            elif op == ">":
                self.emitir("c.lt.s $f2, $f0")
            else:
                self.emitir("c.eq.s $f0, $f2")
            fim = self.novo_rotulo_interno()
            self.emitir("li   $t2, 1")
            self.emitir(f"{'bc1f' if op == '!=' else 'bc1t'} {fim}                    # flag diz que é verdade: fica 1")
            self.emitir("li   $t2, 0")
            self.rotulo(fim)
            self.guardar("$t2", dest)
        else:
            self.carregar(arg1, "$t0")
            self.carregar(arg2, "$t1")
            self.emitir(f"{COMPARACOES_INT[op]:<4} $t2, $t0, $t1")
            self.guardar("$t2", dest)

    def traduzir_print(self, operando):
        """TRANSMIT_HOLO: imprime o valor conforme o tipo e depois uma quebra de linha."""
        tipo = self.tipo_de(operando)
        if tipo == "float":
            self.carregar_float(operando, "$f12")
            self.emitir("li   $v0, 2                      # syscall 2: imprime float ($f12)")
        elif tipo == "string":
            self.carregar(operando, "$a0")
            self.emitir("li   $v0, 4                      # syscall 4: imprime string ($a0)")
        elif tipo == "bool":
            self.carregar(operando, "$t0")
            self.emitir("la   $a0, _texto_false")
            self.emitir("la   $t1, _texto_true")
            self.emitir("movn $a0, $t1, $t0                # se $t0 != 0, troca para \"True\"")
            self.emitir("li   $v0, 4                      # syscall 4: imprime string ($a0)")
        else:
            self.carregar(operando, "$a0")
            self.emitir("li   $v0, 1                      # syscall 1: imprime int ($a0)")
        self.emitir("syscall")
        self.emitir("li   $a0, 10                     # '\\n'")
        self.emitir("li   $v0, 11                     # syscall 11: imprime um caractere")
        self.emitir("syscall")

    def sub_rotinas(self):
        """Acrescenta ao final as sub-rotinas de string que o programa usou."""
        if self.usa_concat:
            self.texto += [
                "",
                "# _concat: $a0 = texto 1, $a1 = texto 2  ->  $v0 = endereço de um texto novo (texto 1 + texto 2)",
                "_concat:",
                "    move $t4, $a0                    # conta o tamanho do texto 1 em $t5",
                "    li   $t5, 0",
                "_concat_tam1:",
                "    lb   $t6, 0($t4)",
                "    beqz $t6, _concat_tam2_ini",
                "    addi $t5, $t5, 1",
                "    addi $t4, $t4, 1",
                "    j    _concat_tam1",
                "_concat_tam2_ini:",
                "    move $t4, $a1                    # soma o tamanho do texto 2",
                "_concat_tam2:",
                "    lb   $t6, 0($t4)",
                "    beqz $t6, _concat_aloca",
                "    addi $t5, $t5, 1",
                "    addi $t4, $t4, 1",
                "    j    _concat_tam2",
                "_concat_aloca:",
                "    move $t7, $a0                    # guarda o texto 1 (o syscall usa $a0)",
                "    addi $a0, $t5, 1                 # tamanho + 1 byte para o 0 final",
                "    li   $v0, 9                      # syscall 9 (sbrk): aloca memória no heap",
                "    syscall",
                "    move $t4, $v0                    # $t4 = posição de escrita no texto novo",
                "_concat_copia1:",
                "    lb   $t6, 0($t7)",
                "    beqz $t6, _concat_copia2",
                "    sb   $t6, 0($t4)",
                "    addi $t4, $t4, 1",
                "    addi $t7, $t7, 1",
                "    j    _concat_copia1",
                "_concat_copia2:",
                "    lb   $t6, 0($a1)",
                "    beqz $t6, _concat_fim",
                "    sb   $t6, 0($t4)",
                "    addi $t4, $t4, 1",
                "    addi $a1, $a1, 1",
                "    j    _concat_copia2",
                "_concat_fim:",
                "    sb   $zero, 0($t4)               # termina o texto com o byte 0",
                "    jr   $ra",
            ]
        if self.usa_comparacao_string:
            self.texto += [
                "",
                "# _str_iguais: $a0 = texto 1, $a1 = texto 2  ->  $v0 = 1 se forem iguais, 0 se não",
                "_str_iguais:",
                "    lb   $t4, 0($a0)",
                "    lb   $t5, 0($a1)",
                "    bne  $t4, $t5, _str_diferentes",
                "    beqz $t4, _str_iguais_sim        # chegou ao fim dos dois juntos: iguais",
                "    addi $a0, $a0, 1",
                "    addi $a1, $a1, 1",
                "    j    _str_iguais",
                "_str_iguais_sim:",
                "    li   $v0, 1",
                "    jr   $ra",
                "_str_diferentes:",
                "    li   $v0, 0",
                "    jr   $ra",
            ]

    def imprimir(self, texto):
        """Imprime o cabeçalho "--- Código Assembly (MIPS) ---" e o programa."""
        print("\n--- Código Assembly (MIPS) ---")
        print(texto, end="")


# =============================================================================
# --- 5. INTERPRETADOR (Para executar a AST e gerar o Holograma) ---
# =============================================================================
#
# Papel: EXECUTAR o programa, percorrendo a AST decorada (interpretador "tree-walking").
# Não executa o TAC: o TAC é a ponte para um futuro back-end; o interpretador é o que faz
# o programa rodar hoje.
#
# Entrada : a AST decorada (só chega aqui se não houve nenhum erro).
# Saída   : as linhas "📡 [HOLOGRAMA]: valor" impressas por TRANSMIT_HOLO.
#
# Decisões de projeto:
#   - Valores JediLang viram valores Python: KYBER_CRYSTAL -> int, BALANCE -> float,
#     PROPHECY -> str (sem as aspas), LIGHT/DARK -> True/False.
#   - MEMÓRIA COM ESCOPOS: uma PILHA de dicionários nome -> valor (self.escopos), a mesma
#     ideia da TabelaSimbolos do semântico. O fundo da pilha é o escopo global; cada bloco
#     de if/else empilha um escopo, o for empilha dois (cabeçalho, onde vive o i, e corpo).
#     Ao sair do bloco, o escopo é desempilhado e as variáveis dele somem.
#       * declarar: grava SEMPRE no escopo do topo (por isso um shadowing cria uma
#         variável nova e não estraga a de fora);
#       * atribuir: altera a variável no escopo mais interno onde ela existe;
#       * buscar: procura do topo para o fundo, e vence a primeira encontrada.
#     Declarações de função ficam no escopo global (nome -> nodo DeclaracaoFuncao).
#   - CHAMADA DE FUNÇÃO: os argumentos são avaliados antes de tudo; depois a pilha vira
#     [global, escopo dos parâmetros]: a função enxerga as globais e os próprios parâmetros,
#     mas não as variáveis locais de quem chamou (escopo léxico). No fim a pilha antiga
#     volta. Isso permite recursão (fatorial(n - 1) não estraga o n de quem chamou).
#   - BECOME_ONE é a exceção RetornoFuncao: ela "pula" para fora de quantos if/for houver
#     dentro do corpo e é capturada em chamar_funcao, que devolve o valor.
#   - Coerções anotadas pelo semântico: só a do retorno precisa ser aplicada aqui; nas
#     contas, o Python já mistura int e float sozinho, e '/' já é divisão real.

class RetornoFuncao(Exception):
    """Exceção usada para implementar BECOME_ONE.

    BECOME_ONE interrompe o corpo da função (mesmo dentro de if/for) e leva o valor de volta.
    Usar exceção evita ter que propagar um "já retornei" manualmente por todos os níveis
    de execução: o Python desempilha tudo até o try de chamar_funcao.

    Atributos:
        valor: o valor calculado no BECOME_ONE (int, float, str ou bool).
    """

    def __init__(self, valor):
        """Parâmetros:
            valor: o valor de retorno, já com a coerção int -> float aplicada se necessário.
        """
        self.valor = valor


class InterpretadorJedilang:
    """Fase 5: executa a AST decorada, comando a comando.

    Atributos:
        ast (dict): o nodo Programa.
        escopos (list[dict[str, object]]): pilha de escopos; escopos[0] é o global
            (variáveis globais e funções declaradas) e escopos[-1] é o mais interno.

    Uso:
        InterpretadorJedilang(ast).executar()
    """

    def __init__(self, ast):
        """Parâmetros:
            ast (dict): a AST que passou por todas as verificações (sem erros).
        """
        self.ast = ast
        self.escopos = [{}]  # começa só com o escopo global

    # --- Memória: pilha de escopos ---

    def entrar_escopo(self):
        """Empilha um escopo vazio (início de um bloco de if/else, for ou função)."""
        self.escopos.append({})

    def sair_escopo(self):
        """Desempilha o escopo atual: as variáveis declaradas nele deixam de existir."""
        self.escopos.pop()

    def declarar(self, nome, valor):
        """FORCE_FLOW: cria a variável no escopo do TOPO, mesmo que o nome exista fora (shadowing)."""
        self.escopos[-1][nome] = valor

    def atribuir(self, nome, valor):
        """x = valor: altera a variável no escopo mais interno onde ela existe.

        O semântico já garantiu que ela foi declarada; se por algum motivo não achar,
        cria no escopo atual (rede de segurança).
        """
        for escopo in reversed(self.escopos):
            if nome in escopo:
                escopo[nome] = valor
                return
        self.escopos[-1][nome] = valor

    def buscar(self, nome):
        """Retorna o valor do nome, procurando do escopo mais interno para o global.

        Lança:
            KeyError: se o nome não existir em nenhum escopo (não acontece depois do semântico).
        """
        for escopo in reversed(self.escopos):
            if nome in escopo:
                return escopo[nome]
        raise KeyError(nome)

    def executar_bloco(self, comandos):
        """Executa uma lista de comandos dentro de um escopo novo, que some ao final.

        O finally garante que o escopo é desempilhado mesmo quando um BECOME_ONE
        (exceção RetornoFuncao) sai do meio do bloco.
        """
        self.entrar_escopo()
        try:
            for stmt in comandos:
                self.executar_statement(stmt)
        finally:
            self.sair_escopo()

    def executar(self):
        """Imprime o cabeçalho da execução e executa os comandos globais em ordem.

        Declarações de função não executam o corpo: só registram a função na memória.
        """
        print("\n---  Executando JediLang ---")
        for statement in self.ast.get("Corpo", []):
            self.executar_statement(statement)

    def executar_statement(self, nodo):
        """Executa um comando.

        Comportamento por tipo de nodo:
          - DeclaracaoFuncao: guarda o nodo na memória com o nome da função;
          - ChamadaFuncaoUsuario (como comando): chama e descarta o retorno;
          - Retorno: avalia, aplica a coerção int -> float se anotada e lança RetornoFuncao;
          - DeclaracaoVariavel / Atribuicao: avalia o valor e grava na memória;
          - ChamadaFuncao (TRANSMIT_HOLO): imprime "📡 [HOLOGRAMA]: valor";
          - CondicionalIf: executa BlocoIf ou BlocoElse conforme a condição;
          - LacoFor: inicializa; enquanto a condição for verdadeira, executa o corpo e o passo.

        Parâmetros:
            nodo (dict): o comando a executar.

        Lança:
            RetornoFuncao: ao executar um BECOME_ONE.
        """
        tipo = nodo.get("TipoNodo")

        if tipo == "DeclaracaoFuncao":
            nome_func = nodo["Nome"]
            self.escopos[0][nome_func] = nodo  # funções ficam sempre no escopo global

        elif tipo == "ChamadaFuncaoUsuario":
            self.chamar_funcao(nodo)  # chamada solta: o valor de retorno é descartado

        elif tipo == "Retorno":
            valor = self.avaliar_expressao(nodo["Valor"])
            if nodo.get("Coercoes", {}).get("Valor") == "int -> float":
                valor = float(valor)  # coerção anotada pelo semântico (função BALANCE devolvendo int)
            raise RetornoFuncao(valor)

        elif tipo == "DeclaracaoVariavel":
            # Valor avaliado ANTES de declarar: em 'FORCE_FLOW x = x;' o x da direita é o de fora
            valor = self.avaliar_expressao(nodo["Valor"])
            self.declarar(nodo["Variavel"], valor)  # cria no escopo atual (shadowing não estraga a de fora)

        elif tipo == "Atribuicao":
            # Altera a variável que já existe (o semântico garantiu isso e que o tipo é compatível)
            valor = self.avaliar_expressao(nodo["Valor"])
            self.atribuir(nodo["Variavel"], valor)

        elif tipo == "ChamadaFuncao" and nodo["Funcao"] == "TRANSMIT_HOLO":
            valor = self.avaliar_expressao(nodo["Argumento"])
            print(f"📡 [HOLOGRAMA]: {valor}")

        elif tipo == "CondicionalIf":
            # TRUST_THE_FORCE (cond) { ... } FEEL_THE_DARK_SIDE { ... }
            # Cada bloco roda num escopo próprio: o que for declarado nele some no fim
            if self.avaliar_expressao(nodo["Condicao"]):
                self.executar_bloco(nodo["BlocoIf"])
            elif nodo["BlocoElse"] is not None:
                self.executar_bloco(nodo["BlocoElse"])

        elif tipo == "LacoFor":
            # Mesma ordem do for do C: inicializa uma vez; testa a condição antes de cada volta;
            # executa o corpo e, depois dele, o passo.
            # Dois escopos, como no semântico e no TAC: o do cabeçalho (onde vive o i, que some
            # quando o laço acaba) e o do corpo (novo a cada volta).
            self.entrar_escopo()
            try:
                self.executar_statement(nodo["Inicializacao"])
                while self.avaliar_expressao(nodo["Condicao"]):
                    self.executar_bloco(nodo["Bloco"])
                    self.executar_statement(nodo["Atualizacao"])
            finally:
                self.sair_escopo()

    def chamar_funcao(self, nodo):
        """Executa uma função do usuário e devolve o valor do BECOME_ONE (ou None se não houver).

        Passos: (1) acha a declaração no escopo global; (2) confere a quantidade de argumentos;
        (3) avalia os argumentos; (4) monta o escopo dos parâmetros e troca a pilha por
        [global, parâmetros]; (5) executa o corpo até o fim ou até um RetornoFuncao;
        (6) devolve a pilha de quem chamou (no finally, então também acontece com BECOME_ONE).

        Parâmetros:
            nodo (dict): ChamadaFuncaoUsuario {"Nome", "Argumentos", ...}.

        Retorna:
            o valor do BECOME_ONE (int, float, str, bool) ou None para função sem retorno.

        Lança:
            RuntimeError: função inexistente ou nº de argumentos errado. Nunca acontece
            num programa que passou pelo semântico; é só uma rede de segurança.

        Exemplo: em fatorial(3) -> fatorial(2) -> fatorial(1), cada chamada roda com a sua
        própria pilha [global, {n: ...}]; ao terminar, a pilha de quem chamou (com o n dele) volta.
        """
        nome_func = nodo["Nome"]
        globais = self.escopos[0]

        if nome_func not in globais or not isinstance(globais[nome_func], dict) or globais[nome_func].get("TipoNodo") != "DeclaracaoFuncao":
            raise RuntimeError(f"Perturbação na força: Função '{nome_func}' não existe.")

        def_funcao = globais[nome_func]
        parametros = def_funcao["Parametros"]
        argumentos = nodo["Argumentos"]

        if len(parametros) != len(argumentos):
            raise RuntimeError(f"Erro em {nome_func}: esperava {len(parametros)} argumentos, recebeu {len(argumentos)}.")

        # Avalia os argumentos ANTES de trocar a pilha (em fatorial(n - 1), o n ainda é o de quem chamou)
        valores_args = [self.avaliar_expressao(arg) for arg in argumentos]

        # Escopo da função: os parâmetros recebem os argumentos.
        # Atenção: a checagem de tipo abaixo compara com "int"/"float"/"string", mas param_dict["Tipo"]
        # guarda a palavra da linguagem ("KYBER_CRYSTAL"...), então ela nunca dispara. Na prática,
        # a verificação de tipos dos argumentos é feita antes, pelo analisador semântico.
        escopo_funcao = {}
        for param_dict, valor in zip(parametros, valores_args):
            tipo_esperado = param_dict["Tipo"]
            nome_param = param_dict["Nome"]

            # Validação estrita de tipo
            if tipo_esperado == "int" and not isinstance(valor, int):
                raise RuntimeError(f"Erro de Tipo: Parâmetro '{nome_param}' esperava int, recebeu {type(valor).__name__}")
            elif tipo_esperado == "float" and not isinstance(valor, float):
                # Facilita a conversão se for int
                if isinstance(valor, int):
                    valor = float(valor)
                else:
                    raise RuntimeError(f"Erro de Tipo: Parâmetro '{nome_param}' esperava float, recebeu {type(valor).__name__}")
            elif tipo_esperado == "string" and not isinstance(valor, str):
                raise RuntimeError(f"Erro de Tipo: Parâmetro '{nome_param}' esperava string, recebeu {type(valor).__name__}")

            escopo_funcao[nome_param] = valor

        # A função enxerga só as globais e os próprios parâmetros, não as locais de quem chamou
        pilha_de_quem_chamou = self.escopos
        self.escopos = [globais, escopo_funcao]

        valor_retorno = None
        try:
            # Executa o bloco de código da função
            for stmt in def_funcao["Bloco"]:
                self.executar_statement(stmt)
        except RetornoFuncao as retorno:
            # BECOME_ONE: o corpo para na hora e o valor volta para quem chamou
            valor_retorno = retorno.valor
        finally:
            # Devolve a pilha de quem chamou (também quando houve BECOME_ONE)
            self.escopos = pilha_de_quem_chamou
        return valor_retorno

    def avaliar_expressao(self, nodo):
        """Calcula o valor de uma expressão (recursivamente, filhos antes do pai).

        Mapeamento para Python:
          - literais: "5" -> 5, "2.5" -> 2.5, '"Yoda"' -> 'Yoda' (sem aspas), LIGHT/DARK -> True/False;
          - variável: valor guardado na memória;
          - chamada de função: valor do BECOME_ONE;
          - + - * /  ->  operadores do Python ('/' é divisão real; '+' de strings concatena);
          - STRONGER_THAN/WEAKER_THAN/EQUALS_THE_BALANCE/DISCORD -> > < == !=;
          - ALLIANCE/AND -> and, DIVIDED/OR -> or.

        Parâmetros:
            nodo (dict): qualquer nodo de expressão.

        Retorna:
            int | float | str | bool | None: o valor calculado (None se o nodo não for reconhecido).

        Exemplo:  (a + b) * c  com a = 5, b = 3, c = 2  ->  16
        """
        tipo = nodo.get("TipoNodo")

        if tipo == "LiteralOuVariavel":
            val = nodo["Valor"]
            if nodo["Tipo"] == "TOKEN_IDENTIFIER":
                # O texto de erro é só uma rede de segurança: o semântico já garante que a variável existe
                try:
                    return self.buscar(val)
                except KeyError:
                    return f"Erro: Variável '{val}' não existe"
            elif nodo["Tipo"] == "TOKEN_INT_LITERAL":
                return int(val)
            elif nodo["Tipo"] == "TOKEN_FLOAT_LITERAL":
                return float(val)
            elif nodo["Tipo"] == "TOKEN_STRING_LITERAL":
                return val.replace('"', '')
            elif val in ("LIGHT", "DARK"):
                return val == "LIGHT"  # LIGHT = verdadeiro, DARK = falso

        elif tipo == "ChamadaFuncaoUsuario":
            # Chamada dentro de expressão: usa o valor do BECOME_ONE
            return self.chamar_funcao(nodo)

        elif tipo == "OperacaoLogica":
            esq = self.avaliar_expressao(nodo["Esquerda"])
            dir = self.avaliar_expressao(nodo["Direita"])
            op = nodo["Operador"]

            if op in ("ALLIANCE", "AND"): return esq and dir
            if op in ("DIVIDED", "OR"): return esq or dir

        elif tipo == "OperacaoMatematica":
            esq = self.avaliar_expressao(nodo["Esquerda"])
            dir = self.avaliar_expressao(nodo["Direita"])
            op = nodo["Operador"]

            if op == "+": return esq + dir
            if op == "-": return esq - dir
            if op == "*": return esq * dir
            if op == "/": return esq / dir

        elif tipo == "OperacaoRelacional":
            esq = self.avaliar_expressao(nodo["Esquerda"])
            dir = self.avaliar_expressao(nodo["Direita"])
            op = nodo["Operador"]

            if op == "STRONGER_THAN": return esq > dir
            if op == "WEAKER_THAN": return esq < dir
            if op == "EQUALS_THE_BALANCE": return esq == dir
            if op == "DISCORD": return esq != dir

        return None


# =============================================================================
# --- 6. EXECUÇÃO PRINCIPAL ---
# =============================================================================
#
# O "main" do compilador: lê o arquivo e encadeia as fases, com uma porta entre elas.
#
#   léxico -> sintático            sempre rodam (para mostrar todos os erros desses níveis)
#   semântico                      só se léxico + sintático não tiveram ERROS
#   diagnósticos                   impressos aqui (erros e avisos de todas as fases juntos)
#   TAC, assembly e interpretador  só se não houver nenhum ERRO (avisos não bloqueiam)
#   AST e tabela de símbolos       sempre impressas no final (para estudo/depuração)
#
# Por que o semântico espera o sintático estar limpo: com erro sintático, o modo pânico
# descarta comandos, e a AST fica incompleta. Uma variável cuja declaração foi descartada
# geraria um falso "não declarada", e assim por diante.
#
# Código de saída do processo: 0 sem erros, 1 com erros (útil para scripts e testes).

nome_arquivo = sys.argv[1] if len(sys.argv) > 1 else "codigo.txt"
# Se não existir a partir da pasta atual, procura na pasta do próprio Jedilang.py
if not os.path.isfile(nome_arquivo):
    caminho_alternativo = os.path.join(os.path.dirname(os.path.abspath(__file__)), nome_arquivo)
    if os.path.isfile(caminho_alternativo):
        nome_arquivo = caminho_alternativo
try:
    with open(nome_arquivo, "r", encoding="utf-8") as arquivo:
        codigo_exemplo = arquivo.read()
except FileNotFoundError:
    print(f"Erro: O arquivo '{nome_arquivo}' não foi encontrado.")
    sys.exit(1)

diagnosticos = RelatorioDiagnosticos(codigo_exemplo)

# Passo 1: Léxico
lista, lacunas_lexicas = tokenize(codigo_exemplo, diagnosticos)

# Passo 2: Sintático (com recuperação em modo pânico)
parser = ParserJedilang(lista, diagnosticos, lacunas_lexicas)
arvore_sintatica = parser.parse()

# Passo 3: Semântico — só roda sobre uma AST íntegra, para não gerar erros em cascata.
# Ele decora a própria AST (TipoInferido, Coercoes, Assinatura) e devolve a tabela de símbolos.
tabela_simbolos = None
if diagnosticos.total_erros() == 0:
    analisador = AnalisadorSemantico(diagnosticos)
    tabela_simbolos = analisador.analisar(arvore_sintatica)
else:
    print("Análise semântica não executada: corrija primeiro os erros léxicos/sintáticos.")

diagnosticos.imprimir()

# Passo 4: Geração de código intermediário (TAC) — só para programas sem erros (avisos não bloqueiam)
gerador_tac = None
if diagnosticos.total_erros() == 0:
    gerador_tac = GeradorTAC(tabela_simbolos)
    gerador_tac.gerar(arvore_sintatica)
    gerador_tac.imprimir()

    # Passo 4.1: Código final (assembly MIPS) a partir do TAC. Também é salvo num .asm ao lado
    # do arquivo-fonte (testes/tac_funcoes.txt -> testes/tac_funcoes.asm), para abrir no MARS.
    gerador_mips = GeradorMIPS(gerador_tac)
    codigo_mips = gerador_mips.gerar()
    gerador_mips.imprimir(codigo_mips)
    arquivo_asm = os.path.splitext(nome_arquivo)[0] + ".asm"
    with open(arquivo_asm, "w", encoding="utf-8") as saida_asm:
        saida_asm.write(codigo_mips)
    print(f"(assembly salvo em {arquivo_asm})")

# Passo 5: Interpretador — só executa programas sem erros (avisos não bloqueiam)
if diagnosticos.total_erros() == 0:
    interpretador = InterpretadorJedilang(arvore_sintatica)
    try:
        interpretador.executar()
    except Exception as erro:
        # Rede de segurança: o programa passou na análise semântica, mas falhou ao executar.
        # Antes das correções no interpretador (feitas junto com o gerador de TAC), isso acontecia
        # com construções que ele ainda não executava (chamada de função dentro de expressão,
        # BECOME_ONE, TRUST_THE_FORCE); hoje todas são suportadas. O que ainda cai aqui são erros que só aparecem em tempo de
        # execução, como divisão por zero com variável (ZeroDivisionError) ou recursão infinita
        # (RecursionError). A mensagem impressa é a mesma de antes.
        print(f"\n[INTERPRETADOR] Execução interrompida: construção ainda não suportada na execução ({type(erro).__name__}: {erro}).")
else:
    print("\nExecução cancelada: o programa contém erros.")

# Imprime a árvore final (decorada com TipoInferido/Coercoes quando o semântico rodou)
print("\n--- Árvore Sintática (AST) Gerada ---")
print(json.dumps(arvore_sintatica, indent=4, ensure_ascii=False))

if tabela_simbolos:
    tabela_simbolos.imprimir()

# Código de saída: 1 se houve algum ERRO (avisos não contam), 0 caso contrário
sys.exit(1 if diagnosticos.total_erros() else 0)
