import re
import json
import os
import sys
from collections import namedtuple

# Saída sempre em UTF-8 (acentos e emojis corretos no painel do VS Code / Code Runner)
sys.stdout.reconfigure(encoding="utf-8")

# --- 0. DIAGNÓSTICOS (Erros e avisos com linha e coluna) ---
#
# Infraestrutura compartilhada por TODAS as fases (léxica, sintática e semântica).
# Em vez de cada fase dar print() ou parar no primeiro problema, todas registram aqui
# seus erros/avisos. No final, o relatório imprime tudo ordenado por posição.
# Isso permite:
#   - mostrar vários erros de uma vez (o usuário corrige tudo numa rodada só);
#   - diferenciar ERRO (bloqueia a execução) de AVISO (só alerta, ex.: variável não usada);
#   - decidir, no main, se o semântico e o interpretador devem rodar (total_erros() == 0).

# Um diagnóstico = severidade ("ERRO"/"AVISO"), fase ("Léxico"/"Sintático"/"Semântico"),
# mensagem e posição no código-fonte.
Diagnostico = namedtuple("Diagnostico", ["severidade", "fase", "mensagem", "linha", "coluna"])


class ErroCompilacao(Exception):
    # Lançado pelo parser para abandonar o comando atual (recuperação em modo pânico)
    def __init__(self, fase, mensagem, linha=None, coluna=None, indice_token=None):
        super().__init__(mensagem)
        self.fase = fase
        self.mensagem = mensagem
        self.linha = linha
        self.coluna = coluna
        self.indice_token = indice_token  # posição na lista de tokens onde o parser falhou


class RelatorioDiagnosticos:
    # Acumula erros e avisos de todas as fases para a compilação não parar na primeira falha
    def __init__(self, codigo_fonte):
        self.linhas_fonte = codigo_fonte.splitlines()
        self.itens = []
        self._vistos = set()

    def _adicionar(self, severidade, fase, mensagem, linha, coluna):
        diagnostico = Diagnostico(severidade, fase, mensagem, linha, coluna)
        if diagnostico in self._vistos:  # mesma mensagem no mesmo ponto: não repete
            return
        self._vistos.add(diagnostico)
        self.itens.append(diagnostico)

    def erro(self, fase, mensagem, linha=None, coluna=None):
        self._adicionar("ERRO", fase, mensagem, linha, coluna)

    def aviso(self, fase, mensagem, linha=None, coluna=None):
        self._adicionar("AVISO", fase, mensagem, linha, coluna)

    def registrar(self, excecao):
        self.erro(excecao.fase, excecao.mensagem, excecao.linha, excecao.coluna)

    def total_erros(self):
        return sum(1 for d in self.itens if d.severidade == "ERRO")

    def total_avisos(self):
        return sum(1 for d in self.itens if d.severidade == "AVISO")

    def imprimir(self):
        print(f"\n--- Diagnósticos: {self.total_erros()} erro(s), {self.total_avisos()} aviso(s) ---")
        for d in sorted(self.itens, key=lambda d: (d.linha or 10**9, d.coluna or 0)):
            local = f"linha {d.linha}, coluna {d.coluna}" if d.linha else "fim do arquivo"
            print(f"[{d.severidade} {d.fase.upper()}] {local}: {d.mensagem}")
            # Mostra a linha do código com um '^' embaixo da coluna do problema
            if d.linha and d.linha <= len(self.linhas_fonte):
                trecho = self.linhas_fonte[d.linha - 1].replace("\t", " ")
                print(f"  {d.linha:>4} | {trecho}")
                print(f"       | {' ' * (d.coluna - 1)}^")


# --- 1. ANALISADOR LÉXICO (O Dicionário) ---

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

# Cada token carrega sua posição no código-fonte (linha e coluna, começando em 1).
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
    # Devolve (lista de tokens, lacunas). As 'lacunas' dizem ao parser onde o léxico
    # descartou algo inválido, para ele não reportar um erro sintático que é só consequência.
    resultado = []
    erros = 0
    linha, inicio_linha = 1, 0  # inicio_linha = índice do 1º caractere da linha atual (para calcular a coluna)
    lacunas = set()  # índices na lista de tokens onde algo inválido foi descartado

    for m in PADRAO_SCANNER.finditer(codigo):
        categoria, lexema = m.lastgroup, m.group()
        coluna = m.start() - inicio_linha + 1

        if categoria == "STRING":
            resultado.append(Token("TOKEN_STRING_LITERAL", lexema, linha, coluna))

        elif categoria in ("SEPARADOR", "PALAVRA"):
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
            break

        quebras = lexema.count("\n")
        if quebras:
            linha += quebras
            inicio_linha = m.start() + lexema.rfind("\n") + 1

    print(f"Tokens encontrados: {len(resultado)} | Erros lexicos: {erros}")
    return resultado, lacunas


# --- 2. ANALISADOR SINTÁTICO (A Gramática LL(1)) ---

class ParserJedilang:
    # Pontos de sincronização do modo pânico: o próximo comando começa em um destes
    INICIO_COMANDO = {"FORCE_FLOW", "COUNCIL_ORDER", "TRUST_THE_FORCE", "TRANSMIT_HOLO", "BECOME_ONE", "TRAINING_ROUTINE"}

    def __init__(self, tokens, diagnosticos, lacunas_lexicas=None):
        self.tokens = tokens
        self.pos = 0
        self.diagnosticos = diagnosticos
        self.lacunas_lexicas = lacunas_lexicas or set()
        if tokens:
            ultimo = tokens[-1]
            self.eof = Token("EOF", "", ultimo.linha, ultimo.coluna + len(ultimo.lexema))
        else:
            self.eof = Token("EOF", "", 1, 1)

    def token_atual(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.eof

    def posicao(self, token=None):
        # Adicionado para o semântico: devolve {"Linha", "Coluna"} do token. Os métodos parse_*
        # espalham esse dicionário no nodo (**pos), e é dali que AnalisadorSemantico.erro() lê a posição.
        token = token or self.token_atual()
        return {"Linha": token.linha, "Coluna": token.coluna}

    def erro(self, mensagem, linha=None, coluna=None):
        token = self.token_atual()
        raise ErroCompilacao("Sintático", mensagem, linha or token.linha, coluna or token.coluna, self.pos)

    def descrever(self, token):
        return "fim do arquivo" if token.tipo == "EOF" else token.lexema

    def consumir(self, tipo_esperado=None, lexema_esperado=None):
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
        return self.parse_Programa()

    def parse_Programa(self):
        corpo = self.parse_StatementList()
        # Recuperação: '}' sem '{' correspondente no nível global
        while self.token_atual().tipo != "EOF":
            token = self.token_atual()
            self.diagnosticos.erro("Sintático", "'}' inesperado (não há '{' correspondente).", token.linha, token.coluna)
            self.pos += 1
            corpo.extend(self.parse_StatementList())
        return {"TipoNodo": "Programa", "Corpo": corpo}

    def parse_StatementList(self):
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
        # Descarta tokens até ';' (consumido), '}' ou o início de um novo comando
        while self.token_atual().tipo != "EOF":
            lexema = self.token_atual().lexema
            if lexema == ";":
                self.pos += 1
                return
            if lexema == "}" or lexema in self.INICIO_COMANDO:
                return
            self.pos += 1

    def parse_Statement(self):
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
        self.consumir(lexema_esperado="COUNCIL_ORDER")
        # Tipo de retorno opcional (ex.: COUNCIL_ORDER KYBER_CRYSTAL soma(...)).
        # Se vier, o semântico confere cada BECOME_ONE contra ele. Se não vier (None),
        # o semântico infere o tipo a partir do primeiro BECOME_ONE.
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
        # Parâmetro tipado: <TIPO> <nome>. O tipo vira o tipo do Simbolo do parâmetro no semântico,
        # que o usa para checar os argumentos de cada chamada. O parser aceita qualquer TOKEN_TIPO_VALOR
        # (inclusive LIGHT/DARK); quem rejeita "LIGHT flag" é o semântico (resolver_tipo).
        tipo_dado = self.consumir(tipo_esperado="TOKEN_TIPO_VALOR")
        pos = self.posicao()
        nome_param = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        return {"Tipo": tipo_dado, "Nome": nome_param, **pos}

    def parse_UserFuncCall(self):
        # Chamada de função do usuário: nome(arg1, arg2, ...). Usada como comando (parse_Statement)
        # e como expressão (parse_Primary). Gera o nodo ChamadaFuncaoUsuario, que o semântico
        # confere contra a assinatura guardada na tabela de símbolos.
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
        self.consumir(lexema_esperado="FORCE_FLOW")
        pos = self.posicao()
        identificador = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(tipo_esperado="TOKEN_ASSIGN")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "DeclaracaoVariavel", "Variavel": identificador, "Valor": expr, **pos}

    def parse_Assignment(self):
        pos = self.posicao()
        identificador = self.consumir(tipo_esperado="TOKEN_IDENTIFIER")
        self.consumir(tipo_esperado="TOKEN_ASSIGN")
        expr = self.parse_Expr()
        return {"TipoNodo": "Atribuicao", "Variavel": identificador, "Valor": expr, **pos}

    def parse_ForStmt(self):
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
        self.consumir(lexema_esperado="{")
        statements = self.parse_StatementList()
        self.consumir(lexema_esperado="}")
        return statements

    def parse_FuncCall(self):
        pos = self.posicao()
        self.consumir(lexema_esperado="TRANSMIT_HOLO")
        self.consumir(lexema_esperado="(")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=")")
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "ChamadaFuncao", "Funcao": "TRANSMIT_HOLO", "Argumento": expr, **pos}

    def parse_ReturnStmt(self):
        pos = self.posicao()
        self.consumir(lexema_esperado="BECOME_ONE")
        expr = self.parse_Expr()
        self.consumir(lexema_esperado=";")
        return {"TipoNodo": "Retorno", "Valor": expr, **pos}

    def parse_Expr(self):
        nodo = self.parse_RelExpr()
        while self.token_atual().lexema in ["ALLIANCE", "DIVIDED", "AND", "OR"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_RelExpr()
            nodo = {"TipoNodo": "OperacaoLogica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_RelExpr(self):
        nodo = self.parse_MathExpr()
        while self.token_atual().lexema in ["STRONGER_THAN", "WEAKER_THAN", "EQUALS_THE_BALANCE", "DISCORD"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_MathExpr()
            nodo = {"TipoNodo": "OperacaoRelacional", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_MathExpr(self):
        nodo = self.parse_Term()
        while self.token_atual().lexema in ["+", "-"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_Term()
            nodo = {"TipoNodo": "OperacaoMatematica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_Term(self):
        nodo = self.parse_Primary()
        while self.token_atual().lexema in ["*", "/"]:
            pos = self.posicao()
            op = self.consumir()
            direito = self.parse_Primary()
            nodo = {"TipoNodo": "OperacaoMatematica", "Operador": op, "Esquerda": nodo, "Direita": direito, **pos}
        return nodo

    def parse_Primary(self):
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


# --- 3. ANALISADOR SEMÂNTICO (Tabela de Símbolos + Visitor) ---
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
    # "int" -> "KYBER_CRYSTAL (int)": mostra o nome da linguagem e o equivalente conhecido
    if tipo in NOMES_JEDI:
        return f"{NOMES_JEDI[tipo]} ({tipo})"
    return tipo

def nome_operador(op):
    # "STRONGER_THAN" -> "'STRONGER_THAN' (>)"
    simbolo = OPERADORES_SIMBOLO.get(op)
    return f"'{op}' ({simbolo})" if simbolo else f"'{op}'"


class Simbolo:
    # Uma entrada da tabela de símbolos: tudo o que o compilador sabe sobre um nome declarado.
    # Variáveis e parâmetros usam 'tipo'. Funções usam 'parametros' e 'tipo_retorno'
    # (o campo 'tipo' delas vale apenas "funcao").
    def __init__(self, nome, categoria, tipo, linha, coluna, parametros=None, tipo_retorno=None, implicito=False):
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
        # Texto do tipo para mensagens e para a tabela impressa.
        # Variável: "KYBER_CRYSTAL (int)". Função: "(KYBER_CRYSTAL (int), ...) -> BALANCE (float)".
        if self.categoria != "funcao":
            return nome_tipo(self.tipo)
        if self.parametros is None:
            return "(?) -> ?"
        params = ", ".join(nome_tipo(p.tipo) for p in self.parametros)
        return f"({params}) -> {nome_tipo(self.tipo_retorno or 'void')}"


class Escopo:
    # Uma "camada" de declarações: o global, o corpo de uma função, um bloco if/else, um for...
    # 'nivel' é a profundidade (0 = global, 1 = dentro de função/bloco, 2 = bloco dentro dele...).
    def __init__(self, nome, nivel):
        self.nome = nome
        self.nivel = nivel
        self.simbolos = {}  # tabela hash: nome -> Simbolo


class TabelaSimbolos:
    # Pilha de tabelas hash: o topo é o escopo mais interno; a busca desce até o global.
    #
    # Exemplo, dentro de um if que está dentro da função 'saudar':
    #     pilha = [global, funcao saudar, bloco if]   <- topo
    # buscar("x") procura primeiro no 'bloco if', depois em 'funcao saudar' e por último no 'global'.
    # Ao sair do if, o escopo é desempilhado e as variáveis dele deixam de ser visíveis.
    def __init__(self):
        self.pilha = []
        self.historico = []  # todos os escopos já criados, na ordem (para imprimir no final)
        self.entrar_escopo("global")

    @property
    def escopo_atual(self):
        return self.pilha[-1]

    @property
    def escopo_global(self):
        return self.pilha[0]

    def entrar_escopo(self, nome):
        # Empilha um escopo novo; o nível é a altura atual da pilha
        escopo = Escopo(nome, len(self.pilha))
        self.pilha.append(escopo)
        self.historico.append(escopo)
        return escopo

    def sair_escopo(self):
        # Desempilha e devolve o escopo (o analisador usa isso para avisar sobre variáveis não lidas)
        return self.pilha.pop()

    def declarar(self, simbolo, escopo=None):
        # Retorna o símbolo conflitante se o nome já existe NESTE escopo; senão insere e retorna None.
        # Só olha o escopo indicado: o mesmo nome num escopo externo NÃO é conflito (é shadowing).
        escopo = escopo or self.escopo_atual
        existente = escopo.simbolos.get(simbolo.nome)
        # Um símbolo implícito (criado na recuperação de erro) pode ser substituído pela declaração real
        if existente and not existente.implicito:
            return existente
        simbolo.escopo, simbolo.nivel = escopo.nome, escopo.nivel
        escopo.simbolos[simbolo.nome] = simbolo
        return None

    def buscar(self, nome):
        # Resolução de nomes: do escopo mais interno para o mais externo; vence o primeiro encontrado
        for escopo in reversed(self.pilha):
            if nome in escopo.simbolos:
                return escopo.simbolos[nome]
        return None

    def buscar_em_escopos_externos(self, nome):
        # Usado para detectar shadowing (mesmo nome em um escopo mais externo)
        for escopo in reversed(self.pilha[:-1]):
            if nome in escopo.simbolos:
                return escopo.simbolos[nome]
        return None

    def imprimir(self):
        # Imprime TODOS os escopos já criados (inclusive os desempilhados), recuados pelo nível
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
    # Padrão Visitor: cada nodo é despachado para o método visitar_<TipoNodo>.
    # Ex.: um nodo {"TipoNodo": "CondicionalIf", ...} chama self.visitar_CondicionalIf(nodo).
    # Assim, a lógica de cada construção fica num método próprio, sem um if/elif gigante,
    # e outra fase (ex.: um gerador de código) poderia herdar desta classe e reaproveitar o despacho.
    def visitar(self, nodo):
        metodo = getattr(self, f"visitar_{nodo['TipoNodo']}", self.visitar_generico)
        return metodo(nodo)

    def visitar_generico(self, nodo):
        raise NotImplementedError(f"Nenhum visitante para o nodo '{nodo['TipoNodo']}'")


class AnalisadorSemantico(VisitanteAST):
    # Comandos retornam None; expressões retornam seu tipo e são anotadas com "TipoInferido".
    # Também pode anotar "Coercoes" (conversões int -> float), e as funções ganham "Assinatura".
    def __init__(self, diagnosticos):
        self.diagnosticos = diagnosticos
        self.tabela = TabelaSimbolos()
        self.funcoes_ativas = []  # pilha de funções sendo analisadas (para validar BECOME_ONE)

    def analisar(self, ast):
        # Ponto de entrada: visita a AST inteira (decorando-a) e devolve a tabela para impressão
        self.visitar(ast)
        return self.tabela

    # --- Utilitários: mensagens, escopos e declarações ---

    def erro(self, mensagem, nodo):
        # A posição vem do próprio nodo (Linha/Coluna gravadas pelo parser)
        self.diagnosticos.erro("Semântico", mensagem, nodo.get("Linha"), nodo.get("Coluna"))

    def aviso(self, mensagem, nodo):
        self.diagnosticos.aviso("Semântico", mensagem, nodo.get("Linha"), nodo.get("Coluna"))

    def entrar_escopo(self, nome):
        self.tabela.entrar_escopo(nome)

    def sair_escopo(self):
        # Ao fechar um escopo, ninguém mais pode ler as variáveis dele: hora de avisar sobre as não usadas
        self.avisar_nao_usados(self.tabela.sair_escopo())

    def avisar_nao_usados(self, escopo):
        # AVISO (não erro) para variáveis/parâmetros declarados cujo valor nunca foi lido.
        # Funções não entram, nem símbolos implícitos (esses já geraram erro de "não declarada").
        for s in escopo.simbolos.values():
            if s.categoria in ("variavel", "parametro") and not s.usado and not s.implicito:
                self.aviso(f"O valor de '{s.nome}' ({ROTULOS[s.categoria]}) nunca é lido.", {"Linha": s.linha, "Coluna": s.coluna})

    def declarar(self, simbolo):
        # Insere o símbolo no escopo atual e reporta dois casos:
        #   - ERRO: o nome já existe NESTE escopo (declaração duplicada, inclusive parâmetro repetido);
        #   - AVISO: o nome existe num escopo EXTERNO (shadowing: a declaração nova esconde a antiga).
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
        # Recuperação: registra o nome com tipo 'erro' para não repetir a mesma mensagem a cada uso.
        # Ex.: 'TRANSMIT_HOLO(poder);' gera "não declarada"; no 'TRANSMIT_HOLO(poder + 1);' seguinte,
        # 'poder' já está na tabela (implícito, tipo erro) e nada mais é reportado.
        simbolo = Simbolo(nome, categoria, TIPO_ERRO, nodo["Linha"], nodo["Coluna"], implicito=True)
        simbolo.usado = True  # não gera o aviso "nunca é lido"
        # Funções vivem no escopo global; variáveis implícitas ficam no escopo atual
        escopo = self.tabela.escopo_global if categoria == "funcao" else None
        self.tabela.declarar(simbolo, escopo)

    def resolver_tipo(self, lexema, nodo, permitir_void):
        # Converte a palavra de tipo escrita no código (parâmetro ou retorno) para o tipo interno.
        # Rejeita valores usados como tipo (LIGHT/DARK) e THE_VOID em parâmetros.
        tipo = TIPOS_DA_LINGUAGEM.get(lexema)
        if tipo is None:
            self.erro(f"'{lexema}' é um valor, não um tipo. Use KYBER_CRYSTAL, BALANCE, PROPHECY ou DESTINY.", nodo)
            return TIPO_ERRO
        if tipo == "void" and not permitir_void:
            self.erro("Parâmetros não podem ser do tipo THE_VOID.", nodo)
            return TIPO_ERRO
        return tipo

    def verificar_compatibilidade(self, tipo_destino, tipo_origem, contexto, nodo_erro, nodo_anotar, chave):
        # Regras de atribuição: tipos iguais, ou coerção implícita int -> float.
        # É a mesma regra para os três lugares onde um valor "entra" num lugar tipado:
        #   - atribuição (x = valor), - argumento de função (param <- arg), - retorno (BECOME_ONE valor).
        # int -> float é ALARGAMENTO (não perde informação): permitido e anotado em "Coercoes".
        # float -> int é ESTREITAMENTO (perderia a parte decimal): proibido.
        # 'contexto' entra na mensagem ("ao atribuir à variável 'x'"); 'nodo_erro' é onde o ^ vai apontar.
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
        # Numa operação que resulta em float, marca na AST qual operando int precisa virar float.
        # Ex.: base * taxa (int * float) -> "Coercoes": {"Esquerda": "int -> float"}
        for lado, tipo in (("Esquerda", tipo_esq), ("Direita", tipo_dir)):
            if tipo == "int":
                nodo.setdefault("Coercoes", {})[lado] = "int -> float"

    def sempre_retorna(self, comandos):
        # True se todo caminho pelos comandos termina em BECOME_ONE.
        # Um bloco "sempre retorna" se tiver um BECOME_ONE direto, ou um if COM else em que os dois
        # lados sempre retornam. Um if sem else não garante nada (a condição pode ser falsa), e um
        # for também não (pode rodar zero vezes). Usado para "nem todos os caminhos retornam"
        # e para "código inalcançável".
        for comando in comandos:
            if comando["TipoNodo"] == "Retorno":
                return True
            if (comando["TipoNodo"] == "CondicionalIf" and comando["BlocoElse"] is not None
                    and self.sempre_retorna(comando["BlocoIf"]) and self.sempre_retorna(comando["BlocoElse"])):
                return True
        return False

    def visitar_bloco(self, comandos):
        # Visita uma lista de comandos em ordem. Se um comando garantidamente retorna, o que vem
        # depois nunca executa: avisa "código inalcançável" (uma vez por bloco), mas continua
        # analisando esses comandos, para que erros dentro deles também apareçam.
        retornou, avisado = False, False
        for comando in comandos:
            if retornou and not avisado:
                self.aviso("Código inalcançável: este comando vem depois de um BECOME_ONE.", comando)
                avisado = True  # avisa só uma vez por bloco
            self.visitar(comando)
            if self.funcoes_ativas and self.sempre_retorna([comando]):
                retornou = True

    def verificar_condicao(self, expr, comando):
        # Condições de TRUST_THE_FORCE e TRAINING_ROUTINE precisam ser DESTINY (bool).
        # Não há conversão "número vira verdadeiro" como em C: TRUST_THE_FORCE (vidas) é erro.
        tipo = self.visitar(expr)
        if tipo not in ("bool", TIPO_ERRO):
            self.erro(f"A condição de {comando} deve ser {nome_tipo('bool')}, ou seja, LIGHT ou DARK, mas é {nome_tipo(tipo)}.", expr)

    # --- Comandos ---

    def visitar_Programa(self, nodo):
        # Raiz da AST: analisa o corpo no escopo global. O global nunca é desempilhado,
        # então os avisos de "nunca é lido" dele são feitos aqui, no final.
        self.visitar_bloco(nodo["Corpo"])
        self.avisar_nao_usados(self.tabela.escopo_global)

    def visitar_DeclaracaoVariavel(self, nodo):
        # FORCE_FLOW x = <expr>;  A linguagem não escreve o tipo da variável: ele é INFERIDO
        # do valor inicial e fica fixo a partir daí (tipagem estática com inferência).
        nome = nodo["Variavel"]
        tipo = self.visitar(nodo["Valor"])  # antes de declarar: 'FORCE_FLOW x = x;' não enxerga o novo x
        if tipo == "void":
            self.erro(f"Não é possível inferir o tipo de '{nome}': THE_VOID não é um valor utilizável.", nodo["Valor"])
            tipo = TIPO_ERRO
        self.declarar(Simbolo(nome, "variavel", tipo, nodo["Linha"], nodo["Coluna"]))

    def visitar_Atribuicao(self, nodo):
        # x = <expr>;  A variável precisa existir (num escopo visível) e o valor precisa caber no tipo dela.
        # Atribuir não marca 'usado': escrever numa variável não é ler o valor dela.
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
        # COUNCIL_ORDER [TIPO] nome(params) { ... }
        # Passos: (1) só no global; (2) resolve os tipos de retorno e dos parâmetros; (3) registra a
        # função ANTES do corpo (permite recursão); (4) abre o escopo da função com os parâmetros;
        # (5) analisa o corpo; (6) confere se todos os caminhos retornam; (7) grava a assinatura na AST.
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
        # BECOME_ONE <expr>;  Precisa estar dentro de uma função. Com retorno declarado, o valor
        # precisa ser compatível. Sem retorno declarado, este BECOME_ONE ajuda a INFERIR o tipo.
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
        # TRUST_THE_FORCE (cond) { ... } FEEL_THE_DARK_SIDE { ... }
        # A condição é avaliada no escopo de fora; cada bloco ganha um escopo próprio, então uma
        # variável declarada dentro do if não existe depois dele (nem no else).
        self.verificar_condicao(nodo["Condicao"], "TRUST_THE_FORCE")
        self.entrar_escopo(f"bloco if (linha {nodo['Linha']})")
        self.visitar_bloco(nodo["BlocoIf"])
        self.sair_escopo()
        if nodo["BlocoElse"] is not None:
            self.entrar_escopo(f"bloco else (linha {nodo['Linha']})")
            self.visitar_bloco(nodo["BlocoElse"])
            self.sair_escopo()

    def visitar_LacoFor(self, nodo):
        # Escopo do cabeçalho (variável de controle) + escopo do corpo.
        # TRAINING_ROUTINE (FORCE_FLOW i = 0; i WEAKER_THAN n; i = i + 1) { ... }
        # 'i' vive no escopo do cabeçalho: é visível na condição, na atualização e no corpo,
        # mas não depois do laço. O corpo tem escopo próprio, aninhado dentro do cabeçalho.
        self.entrar_escopo(f"for (linha {nodo['Linha']})")
        self.visitar(nodo["Inicializacao"])
        self.verificar_condicao(nodo["Condicao"], "TRAINING_ROUTINE")
        self.visitar(nodo["Atualizacao"])
        self.entrar_escopo(f"bloco for (linha {nodo['Linha']})")
        self.visitar_bloco(nodo["Bloco"])
        self.sair_escopo()
        self.sair_escopo()

    def visitar_ChamadaFuncao(self, nodo):
        # TRANSMIT_HOLO(<expr>);  Função embutida de saída: aceita qualquer tipo, exceto o resultado
        # de uma função THE_VOID (não há valor a imprimir).
        tipo = self.visitar(nodo["Argumento"])  # TRANSMIT_HOLO aceita qualquer tipo com valor
        if tipo == "void" and nodo["Argumento"]["TipoNodo"] == "ChamadaFuncaoUsuario":
            self.erro(f"A função '{nodo['Argumento']['Nome']}' não retorna valor (THE_VOID); não há o que transmitir com TRANSMIT_HOLO.", nodo["Argumento"])

    def visitar_ChamadaFuncaoUsuario(self, nodo):
        # nome(args)  Funciona como comando e como expressão. Verifica, em ordem:
        #   1. a função existe?  2. o nome é mesmo uma função (e não uma variável)?
        #   3. a quantidade de argumentos bate?  4. o tipo de cada argumento é compatível com o parâmetro?
        # O tipo da expressão é o tipo de retorno da função.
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
        # Folha da árvore. Literal: o tipo vem do próprio token (5 -> int, 2.5 -> float, "a" -> string,
        # LIGHT/DARK -> bool). Identificador: o tipo vem da tabela de símbolos.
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
        # Resolve uma variável usada numa expressão: precisa estar declarada e não pode ser uma função.
        # Marca o símbolo como 'usado' (o valor foi lido).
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
        # + - * /   Regras de tipo:
        #   string + string        -> string (concatenação; só o '+')
        #   int  op int            -> int    (exceto '/', que dá float)
        #   int  op float (ou inv.) -> float (o int sofre coerção, anotada em "Coercoes")
        #   qualquer outra mistura -> ERRO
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
        # Só detecta divisão por zero com LITERAL (x / 0, x / 0.0). Com variável (x / y) o valor
        # só é conhecido em tempo de execução, então não dá para checar aqui.
        return (nodo["TipoNodo"] == "LiteralOuVariavel" and nodo["Tipo"] in ("TOKEN_INT_LITERAL", "TOKEN_FLOAT_LITERAL")
                and float(nodo["Valor"]) == 0)

    def visitar_OperacaoRelacional(self, nodo):
        # STRONGER_THAN (>) / WEAKER_THAN (<): só entre números (int/float, misturados ou não).
        # EQUALS_THE_BALANCE (==) / DISCORD (!=): números entre si, ou dois valores do MESMO tipo
        # (string com string, bool com bool). Nunca com THE_VOID. O resultado é sempre bool.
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
        # ALLIANCE/AND (e) e DIVIDED/OR (ou): os dois lados precisam ser bool. O resultado é bool.
        # Cada lado é checado separadamente, para a mensagem dizer qual operando está errado.
        op = nodo["Operador"]
        for lado in ("Esquerda", "Direita"):
            tipo = self.visitar(nodo[lado])
            if tipo not in ("bool", TIPO_ERRO):
                self.erro(f"Operador lógico {nome_operador(op)} exige operandos {nome_tipo('bool')}; o operando da {lado.lower()} é {nome_tipo(tipo)}.", nodo[lado])
        nodo["TipoInferido"] = "bool"
        return "bool"


# --- 4. GERADOR DE CÓDIGO INTERMEDIÁRIO (TAC: Three-Address Code) ---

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
InstrucaoTAC = namedtuple("InstrucaoTAC", ["op", "dest", "arg1", "arg2"])


def formatar_tac(instrucao):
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
    # Percorre a AST em pós-ordem: os filhos são visitados antes do nó que depende deles.
    # Expressões devolvem o OPERANDO onde o resultado ficou (nome, literal ou temporário);
    # comandos devolvem None. As instruções vão para a lista self.instrucoes.
    def __init__(self, tabela=None):
        self.instrucoes = []
        self.contador_temp = 0
        self.contador_rotulo = 0
        self.escopos = [{}]  # pilha: nome no código-fonte -> nome usado no TAC
        # Nomes que o usuário usou: temporários e variáveis renomeadas não podem colidir com eles
        self.nomes_usados = set()
        if tabela:
            for escopo in tabela.historico:
                self.nomes_usados.update(escopo.simbolos)

    def gerar(self, ast):
        self.visitar(ast)
        return self.instrucoes

    def texto(self):
        return "\n".join(formatar_tac(i) for i in self.instrucoes)

    def imprimir(self):
        print("\n--- Código Intermediário (TAC) ---")
        print(self.texto())

    # --- Utilitários: emissão, temporários, rótulos e escopos ---

    def emitir(self, op, dest=None, arg1=None, arg2=None):
        self.instrucoes.append(InstrucaoTAC(op, dest, arg1, arg2))

    def novo_temp(self):
        while True:
            self.contador_temp += 1
            nome = f"t{self.contador_temp}"
            if nome not in self.nomes_usados:  # pula 't1' se o usuário já tiver uma variável 't1'
                return nome

    def novo_rotulo(self):
        self.contador_rotulo += 1
        return f".L{self.contador_rotulo}"  # o '.' impede colisão com nomes de funções

    def entrar_escopo(self):
        self.escopos.append({})

    def sair_escopo(self):
        self.escopos.pop()

    def declarar(self, nome):
        # O TAC é uma lista plana, sem blocos: se o nome oculta (shadowing) outro visível,
        # a nova variável recebe um nome único para não sobrescrever a de fora.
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
        for escopo in reversed(self.escopos):
            if nome in escopo:
                return escopo[nome]
        return nome

    def converter(self, nodo, chave, operando):
        # Aplica a coerção int -> float que o analisador semântico anotou em nodo["Coercoes"][chave]
        if nodo.get("Coercoes", {}).get(chave) != "int -> float":
            return operando
        if re.fullmatch(r"\d+", operando):
            return str(float(operando))  # literal inteiro vira literal float: 2 -> 2.0
        temp = self.novo_temp()
        self.emitir("int2float", temp, operando)
        return temp

    def gerar_bloco(self, comandos):
        for comando in comandos:
            if comando["TipoNodo"] == "ChamadaFuncaoUsuario":
                self.gerar_chamada(comando, usa_valor=False)  # chamada solta: ninguém lê o retorno
            else:
                self.visitar(comando)

    # --- Programa e funções ---

    def visitar_Programa(self, nodo):
        # Código global primeiro, terminado por 'halt'; as funções vêm depois.
        # Assim a execução nunca "cai" dentro do corpo de uma função.
        funcoes = [c for c in nodo["Corpo"] if c["TipoNodo"] == "DeclaracaoFuncao"]
        globais = [c for c in nodo["Corpo"] if c["TipoNodo"] != "DeclaracaoFuncao"]
        self.gerar_bloco(globais)
        self.emitir("halt")
        for funcao in funcoes:
            self.visitar(funcao)

    def visitar_DeclaracaoFuncao(self, nodo):
        self.emitir("label", nodo["Nome"])
        self.entrar_escopo()
        for parametro in nodo["Parametros"]:
            self.declarar(parametro["Nome"])
        self.gerar_bloco(nodo["Bloco"])
        self.sair_escopo()
        if not self.instrucoes or self.instrucoes[-1].op != "return":
            self.emitir("return")  # return implícito (função sem BECOME_ONE no final)

    def visitar_Retorno(self, nodo):
        valor = self.visitar(nodo["Valor"])
        valor = self.converter(nodo, "Valor", valor)
        self.emitir("return", arg1=valor)

    def gerar_chamada(self, nodo, usa_valor):
        # Como no slide da aula 12: cada argumento é avaliado, da esquerda para a direita,
        # e logo emitido com 'param'. Depois vem o 'call' com o nº de argumentos.
        for i, arg in enumerate(nodo["Argumentos"], start=1):
            valor = self.visitar(arg)
            valor = self.converter(nodo, f"Argumento {i}", valor)
            self.emitir("param", arg1=valor)
        destino = self.novo_temp() if usa_valor else None
        self.emitir("call", destino, nodo["Nome"], len(nodo["Argumentos"]))
        return destino

    def visitar_ChamadaFuncaoUsuario(self, nodo):
        return self.gerar_chamada(nodo, usa_valor=True)

    # --- Comandos ---

    def visitar_DeclaracaoVariavel(self, nodo):
        valor = self.visitar(nodo["Valor"])  # antes de declarar: 'FORCE_FLOW x = x;' usa o x de fora
        valor = self.converter(nodo, "Valor", valor)
        self.emitir("=", self.declarar(nodo["Variavel"]), valor)

    def visitar_Atribuicao(self, nodo):
        valor = self.visitar(nodo["Valor"])
        valor = self.converter(nodo, "Valor", valor)
        self.emitir("=", self.resolver(nodo["Variavel"]), valor)

    def visitar_ChamadaFuncao(self, nodo):
        # TRANSMIT_HOLO(expr);
        valor = self.visitar(nodo["Argumento"])
        self.emitir("print", arg1=valor)

    def visitar_CondicionalIf(self, nodo):
        condicao = self.visitar(nodo["Condicao"])
        tem_else = nodo["BlocoElse"] is not None
        rotulo_else = self.novo_rotulo() if tem_else else None
        rotulo_fim = self.novo_rotulo()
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
        rotulo_ini = self.novo_rotulo()
        rotulo_fim = self.novo_rotulo()
        self.entrar_escopo()  # cabeçalho: a variável de controle vive aqui
        self.visitar(nodo["Inicializacao"])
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
        if nodo["Tipo"] == "TOKEN_IDENTIFIER":
            return self.resolver(nodo["Valor"])
        return nodo["Valor"]  # literal (inteiro, float, string com aspas, LIGHT/DARK): é a própria folha

    def gerar_binaria(self, nodo):
        # Pós-ordem: esquerda, direita e só então a operação, que ganha um temporário novo
        esquerda = self.visitar(nodo["Esquerda"])
        direita = self.visitar(nodo["Direita"])
        esquerda = self.converter(nodo, "Esquerda", esquerda)
        direita = self.converter(nodo, "Direita", direita)
        temp = self.novo_temp()
        operador = OPERADORES_SIMBOLO.get(nodo["Operador"], nodo["Operador"])
        self.emitir(operador, temp, esquerda, direita)
        return temp

    visitar_OperacaoMatematica = gerar_binaria
    visitar_OperacaoRelacional = gerar_binaria
    visitar_OperacaoLogica = gerar_binaria


# --- 5. INTERPRETADOR (Para executar a AST e gerar o Holograma) ---

class RetornoFuncao(Exception):
    # BECOME_ONE: interrompe o corpo da função (mesmo dentro de if/for) e leva o valor de volta
    def __init__(self, valor):
        self.valor = valor


class InterpretadorJedilang:
    def __init__(self, ast):
        self.ast = ast
        self.memoria = {}

    def executar(self):
        print("\n---  Executando JediLang ---")
        for statement in self.ast.get("Corpo", []):
            self.executar_statement(statement)

    def executar_statement(self, nodo):
        tipo = nodo.get("TipoNodo")

        if tipo == "DeclaracaoFuncao":
            nome_func = nodo["Nome"]
            self.memoria[nome_func] = nodo

        elif tipo == "ChamadaFuncaoUsuario":
            self.chamar_funcao(nodo)  # chamada solta: o valor de retorno é descartado

        elif tipo == "Retorno":
            valor = self.avaliar_expressao(nodo["Valor"])
            if nodo.get("Coercoes", {}).get("Valor") == "int -> float":
                valor = float(valor)  # coerção anotada pelo semântico (função BALANCE devolvendo int)
            raise RetornoFuncao(valor)

        elif tipo == "DeclaracaoVariavel" or tipo == "Atribuicao":
            nome_var = nodo["Variavel"]
            valor = self.avaliar_expressao(nodo["Valor"])
            self.memoria[nome_var] = valor

        elif tipo == "ChamadaFuncao" and nodo["Funcao"] == "TRANSMIT_HOLO":
            valor = self.avaliar_expressao(nodo["Argumento"])
            print(f"📡 [HOLOGRAMA]: {valor}")

        elif tipo == "CondicionalIf":
            # TRUST_THE_FORCE (cond) { ... } FEEL_THE_DARK_SIDE { ... }
            if self.avaliar_expressao(nodo["Condicao"]):
                for stmt in nodo["BlocoIf"]:
                    self.executar_statement(stmt)
            elif nodo["BlocoElse"] is not None:
                for stmt in nodo["BlocoElse"]:
                    self.executar_statement(stmt)

        elif tipo == "LacoFor":
            self.executar_statement(nodo["Inicializacao"])
            while self.avaliar_expressao(nodo["Condicao"]):
                for stmt in nodo["Bloco"]:
                    self.executar_statement(stmt)
                self.executar_statement(nodo["Atualizacao"])

    def chamar_funcao(self, nodo):
        # Executa uma função do usuário e devolve o valor do BECOME_ONE (ou None se não houver)
        nome_func = nodo["Nome"]

        if nome_func not in self.memoria or self.memoria[nome_func].get("TipoNodo") != "DeclaracaoFuncao":
            raise RuntimeError(f"Perturbação na força: Função '{nome_func}' não existe.")

        def_funcao = self.memoria[nome_func]
        parametros = def_funcao["Parametros"]
        argumentos = nodo["Argumentos"]

        if len(parametros) != len(argumentos):
            raise RuntimeError(f"Erro em {nome_func}: esperava {len(parametros)} argumentos, recebeu {len(argumentos)}.")

        # Avalia os argumentos ANTES de trocar a memória (em fatorial(n - 1), o n ainda é o de quem chamou)
        valores_args = [self.avaliar_expressao(arg) for arg in argumentos]

        estado_anterior = {}
        # Passa os argumentos para os parâmetros, guardando o valor antigo de nomes iguais para restaurá-lo depois.
        # Atenção: a checagem de tipo abaixo compara com "int"/"float"/"string", mas param_dict["Tipo"]
        # guarda a palavra da linguagem ("KYBER_CRYSTAL"...), então ela nunca dispara. Na prática,
        # a verificação de tipos dos argumentos é feita antes, pelo analisador semântico.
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

            if nome_param in self.memoria:
                estado_anterior[nome_param] = self.memoria[nome_param]
            self.memoria[nome_param] = valor
        # -----------------------------------------------------------------------------

        valor_retorno = None
        try:
            # Executa o bloco de código da função
            for stmt in def_funcao["Bloco"]:
                self.executar_statement(stmt)
        except RetornoFuncao as retorno:
            # BECOME_ONE: o corpo para na hora e o valor volta para quem chamou
            valor_retorno = retorno.valor
        finally:
            # Restaura a memória original para não vazar escopo (também quando houve BECOME_ONE)
            for param_dict in parametros:
                nome_param = param_dict["Nome"]
                if nome_param in estado_anterior:
                    self.memoria[nome_param] = estado_anterior[nome_param]
                else:
                    del self.memoria[nome_param]
        return valor_retorno

    def avaliar_expressao(self, nodo):
        tipo = nodo.get("TipoNodo")

        if tipo == "LiteralOuVariavel":
            val = nodo["Valor"]
            if nodo["Tipo"] == "TOKEN_IDENTIFIER":
                return self.memoria.get(val, f"Erro: Variável '{val}' não existe")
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


# --- 6. EXECUÇÃO PRINCIPAL ---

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

# Passo 5: Interpretador — só executa programas sem erros (avisos não bloqueiam)
if diagnosticos.total_erros() == 0:
    interpretador = InterpretadorJedilang(arvore_sintatica)
    try:
        interpretador.executar()
    except Exception as erro:
        # O programa passou na análise semântica, mas usa algo que o interpretador ainda não executa
        # (ex.: chamada de função dentro de expressão, BECOME_ONE, TRUST_THE_FORCE)
        print(f"\n[INTERPRETADOR] Execução interrompida: construção ainda não suportada na execução ({type(erro).__name__}: {erro}).")
else:
    print("\nExecução cancelada: o programa contém erros.")

# Imprime a árvore final (decorada com TipoInferido/Coercoes quando o semântico rodou)
print("\n--- Árvore Sintática (AST) Gerada ---")
print(json.dumps(arvore_sintatica, indent=4, ensure_ascii=False))

if tabela_simbolos:
    tabela_simbolos.imprimir()

sys.exit(1 if diagnosticos.total_erros() else 0)
