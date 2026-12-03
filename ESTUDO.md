# Material de estudo: compilador JediLang

Guia para a apresentação final de Compiladores. Todos os nomes de classes e funções citados existem em [Jedilang/Jedilang.py](Jedilang/Jedilang.py), e todas as saídas mostradas foram obtidas rodando os testes de [Jedilang/testes/](Jedilang/testes/).

**Sumário**

1. [Visão geral: as 5 fases](#1-visão-geral-as-5-fases)
2. [Cada fase no código](#2-cada-fase-no-código)
3. [Semântico em detalhe](#3-semântico-em-detalhe)
4. [TAC em detalhe](#4-tac-em-detalhe) (inclui [do TAC ao assembly MIPS](#do-tac-ao-assembly-mips))
5. [Roteiro de apresentação (10 minutos)](#5-roteiro-de-apresentação-10-minutos)
6. [15 perguntas prováveis](#6-15-perguntas-prováveis)
7. [Limitações conhecidas](#7-limitações-conhecidas)

---

## 1. Visão geral: as 5 fases

```
código-fonte (texto)
   │  1. LÉXICO ─────────── tokenize()
   ▼
lista de Token(tipo, lexema, linha, coluna)  +  lacunas
   │  2. SINTÁTICO ──────── ParserJedilang.parse()          (LL(1), modo pânico)
   ▼
AST (dicionários com "TipoNodo", "Linha", "Coluna")
   │  3. SEMÂNTICO ──────── AnalisadorSemantico.analisar()  (só se 0 erros até aqui)
   ▼
AST DECORADA (+ TipoInferido, Coercoes, Assinatura)  +  TabelaSimbolos
   │  4. TAC ────────────── GeradorTAC.gerar()              (só se 0 erros)
   ▼
lista de InstrucaoTAC  →  "t1 = a + b", "ifFalse t1 goto .L1", ...
   │  4.1 ASSEMBLY ──────── GeradorMIPS.gerar()             (só se 0 erros)
   ▼
programa MIPS (.asm)   →  "lw $t0, var_a", "add $t2, $t0, $t1", ...  (roda no simulador MARS)

AST DECORADA
   │  5. EXECUÇÃO ───────── InterpretadorJedilang.executar() (só se 0 erros)
   ▼
📡 [HOLOGRAMA]: ...
```

Três pontos que costumam virar pergunta:

- **Um relatório para todas as fases.** `RelatorioDiagnosticos` (seção 0) junta erros e avisos de todas as fases com linha e coluna. A compilação não para no primeiro erro, e o relatório sai ordenado por posição, com um `^` embaixo da coluna.
- **Portas entre as fases.** O "main" (seção 6) só chama o semântico se léxico e sintático terminaram sem erro. TAC e interpretador só rodam se não houver nenhum erro. **Avisos não bloqueiam nada.**
- **O interpretador executa a AST, não o TAC.** O TAC é a representação intermediária; a partir dele, o `GeradorMIPS` (seção 4.1 do código) gera o assembly MIPS, que é o código final. O assembly é impresso e salvo num `.asm` ao lado do arquivo-fonte, para rodar no simulador MARS.

Ordem da saída de cada execução: contagem de tokens → diagnósticos → TAC → assembly MIPS → execução → AST em JSON → tabela de símbolos. O processo termina com código 0 se não houve erro e 1 se houve.

---

## 2. Cada fase no código

### Fase 1: Léxico (seção 1)

| Nome | O que faz |
|---|---|
| `tokens` (dict) | Categoria → regex. A ordem importa: palavras-chave antes de `TOKEN_IDENTIFIER` e float antes de int. |
| `Token` (namedtuple) | `tipo`, `lexema`, `linha`, `coluna`. |
| `PADRAO_SCANNER` | Um único regex com grupos nomeados (`ESPACO`, `COMENTARIO_BLOCO`, `STRING`, `STRING_ABERTA`, `SEPARADOR`, `PALAVRA`...). |
| `tokenize(codigo, diagnosticos)` | Varre o texto, ignora espaços e comentários, classifica cada pedaço com `re.fullmatch` e devolve `(tokens, lacunas)`. |

- **Como diferencia palavra-chave de identificador?** Testa as categorias na ordem do dicionário com `fullmatch`, e `TOKEN_CHAVE` vem primeiro. Por ser *full* match, `FEEL_THE_DARK_SIDEcl` não casa com a palavra-chave e vira identificador.
- **Recuperação léxica:** símbolo desconhecido e string sem fechar são reportados e **descartados**. O índice onde isso aconteceu vira uma "lacuna", e o parser não reporta o erro sintático que é só consequência disso.

```
FORCE_FLOW c = 3 $ 4;
→ tokens: FORCE_FLOW  c  =  3  4  ;        ('$' descartado, lacuna no índice 4)
→ [ERRO LÉXICO] linha 4, coluna 18: Símbolo desconhecido '$' (perturbação na Força).
```

### Fase 2: Sintático (seção 2)

| Nome | O que faz |
|---|---|
| `ParserJedilang` | Parser LL(1) por descida recursiva: um método `parse_<Regra>` por regra da gramática. |
| `token_atual()` / `consumir()` | Lookahead de 1 token / "match": confere o token esperado e avança. |
| `parse_StatementList()` | Lê comandos dentro de `try`. É **onde mora o modo pânico**. |
| `sincronizar()` | Descarta tokens até `;` (consome), `}` ou início de comando (`INICIO_COMANDO`). |
| `ErroCompilacao` | Exceção lançada para abandonar o comando com erro. |
| `posicao()` | Grava `Linha`/`Coluna` em cada nodo (usadas nas mensagens do semântico). |

Gramática (o bloco completo está no início da seção 2 do código):

```
Statement  → VarDecl | FunctionDecl | IfStmt | ForStmt | FuncCall | ReturnStmt
           | UserFuncCall ';' | Assignment ';'
IfStmt     → TRUST_THE_FORCE '(' Expr ')' Block [FEEL_THE_DARK_SIDE Block]
ForStmt    → TRAINING_ROUTINE '(' VarDecl Expr ';' Assignment ')' Block
Expr       → RelExpr  { (ALLIANCE | DIVIDED | AND | OR) RelExpr }
RelExpr    → MathExpr { (STRONGER_THAN | WEAKER_THAN | EQUALS_THE_BALANCE | DISCORD) MathExpr }
MathExpr   → Term     { ('+' | '-') Term }
Term       → Primary  { ('*' | '/') Primary }
Primary    → UserFuncCall | ID | INT | FLOAT | STRING | TIPO_VALOR | '(' Expr ')'
```

- **Precedência pela gramática:** quanto mais "funda" a regra, mais forte ela prende. `Term` (`*` `/`) fica abaixo de `MathExpr` (`+` `-`), então `2 + 2 * 4` monta o `2 * 4` primeiro.
- **Sem recursão à esquerda:** `MathExpr → MathExpr + Term` entraria em loop. Por isso virou `Term { + Term }`, um `while` que ainda produz associatividade à esquerda.

Exemplo de recuperação ([testes/sintatico_erros.txt](Jedilang/testes/sintatico_erros.txt)):

```
FORCE_FLOW a = 1          ← "Esperava ';', encontrou 'FORCE_FLOW'"  (sincroniza no FORCE_FLOW seguinte)
FORCE_FLOW b = ;          ← "Esperava expressão, encontrou ';'"     (sincroniza consumindo o ';')
TRANSMIT_HOLO(a);         ← lido normalmente
```

### Fase 3: Semântico (seção 3)

| Nome | O que faz |
|---|---|
| `Simbolo` | Entrada da tabela: nome, categoria (`variavel`/`parametro`/`funcao`), tipo, posição, `parametros`, `tipo_retorno`, `usado`, `implicito`. |
| `Escopo` | Uma camada: nome, nível e um dict (tabela hash) nome → `Simbolo`. |
| `TabelaSimbolos` | Pilha de `Escopo`: `entrar_escopo`, `sair_escopo`, `declarar`, `buscar`, `buscar_em_escopos_externos`. |
| `VisitanteAST` | Padrão Visitor: `visitar(nodo)` chama `visitar_<TipoNodo>`. |
| `AnalisadorSemantico` | Um `visitar_*` por construção; verifica e **decora** a AST. |

```
FORCE_FLOW nome = "Luke";
FORCE_FLOW x = nome * 2;
→ [ERRO SEMÂNTICO] Operador '*' não pode ser aplicado a PROPHECY (string) e KYBER_CRYSTAL (int).
```

### Fase 4: Código intermediário / TAC (seção 4)

| Nome | O que faz |
|---|---|
| `InstrucaoTAC` | Quádrupla `(op, dest, arg1, arg2)`. |
| `formatar_tac()` | Transforma a quádrupla em texto (`t1 = a + b`, `ifFalse t1 goto .L1`...). |
| `GeradorTAC` | Visitor em pós-ordem. Usa `novo_temp()`, `novo_rotulo()`, `emitir()`, `converter()` (int2float), `gerar_chamada()` (param/call) e `gerar_binaria()`. |

```
FORCE_FLOW d = (a + b) * c;   →   t1 = a + b
                                  t2 = t1 * c
                                  d = t2
```

### Fase 4.1: Código final / assembly MIPS (seção 4.1)

| Nome | O que faz |
|---|---|
| `GeradorMIPS` | Traduz cada instrução TAC em algumas instruções MIPS: `traduzir()` (escolhe pelo `op`), `traduzir_aritmetica()`, `traduzir_comparacao()`, `traduzir_print()`, `prologo()`/`epilogo()` (frame da função). |
| `GeradorTAC.tipos` / `.funcoes` | Anotações que o GeradorTAC agora guarda para o back-end: o tipo de cada nome do TAC e os parâmetros/retorno de cada função. O texto do TAC não muda. |

```
t1 = a + b   →   lw   $t0, var_a
                 lw   $t1, var_b
                 add  $t2, $t0, $t1
                 sw   $t2, var_t1
```

### Fase 5: Interpretador (seção 5)

| Nome | O que faz |
|---|---|
| `InterpretadorJedilang` | Percorre a AST: `executar_statement` (comandos), `avaliar_expressao` (expressões), `chamar_funcao`. |
| `RetornoFuncao` | Exceção que implementa `BECOME_ONE`: sai de qualquer profundidade de if/for e volta para `chamar_funcao`. |
| `escopos` | Memória em **pilha de escopos** (lista de dicts), como a tabela de símbolos: `declarar` grava no topo, `atribuir` altera onde a variável existe, `buscar` vai do topo ao global. `executar_bloco` empilha e desempilha um escopo para cada bloco de if/else e corpo de for. |

```
COUNCIL_ORDER KYBER_CRYSTAL fatorial(KYBER_CRYSTAL n) {
    TRUST_THE_FORCE (n WEAKER_THAN 2) { BECOME_ONE 1; }
    BECOME_ONE n * fatorial(n - 1);
}
FORCE_FLOW f5 = fatorial(5) + 0.5;
TRANSMIT_HOLO(f5);                       → 📡 [HOLOGRAMA]: 120.5
```

Em `chamar_funcao`, os argumentos são avaliados **antes** de trocar a memória. Depois a pilha vira `[global, escopo dos parâmetros]`: a função vê as globais e os próprios parâmetros, mas não as locais de quem chamou (escopo léxico). No `finally`, a pilha de quem chamou volta. É isso que faz a recursão funcionar.

---

## 3. Semântico em detalhe

### Tabela de símbolos com pilha de escopos

- Cada **função**, **bloco de if/else** e **for** empilha um `Escopo` novo. O for empilha dois: um para o cabeçalho, onde vive o `i`, e outro para o corpo.
- `buscar(nome)` percorre a pilha **do topo para o fundo**, e vence o primeiro encontrado.
- `declarar()` só procura conflito **no escopo atual**. O mesmo nome num escopo externo não é erro, é shadowing.
- Ao sair do escopo (`sair_escopo`), as variáveis dele somem e é feito o aviso de "nunca é lido". O escopo continua em `historico`, por isso aparece na tabela impressa no final.
- Por que hash + pilha: busca e inserção O(1) em média por escopo, e entrar e sair de um bloco é só empilhar e desempilhar.

```
pilha dentro do if da função saudar:  [global, funcao saudar, bloco if]  ← topo
```

### Padrão Visitor

`VisitanteAST.visitar(nodo)` usa `getattr(self, "visitar_" + nodo["TipoNodo"])`. Cada construção tem seu método e não existe um `if/elif` gigante. O mesmo despacho é herdado por **duas** fases: `AnalisadorSemantico` e `GeradorTAC`. Como a AST é feita de dicts, e não de classes com `accept()`, o despacho é pelo nome em `"TipoNodo"`.

### Tipo "erro" contra erros em cascata

Uma expressão que já deu erro recebe o tipo `"erro"`, que é **compatível com tudo**. Assim um erro não gera outros erros em cadeia. Nomes não declarados entram na tabela como símbolos **implícitos** (tipo erro), para a mensagem não se repetir. Exemplos de [testes/semantico_erros.txt](Jedilang/testes/semantico_erros.txt):

```
FORCE_FLOW x = nome * 2;      // ERRO, e x fica com tipo "erro"
FORCE_FLOW y = x + 1;         // nenhum erro novo ("erro" + int é aceito em silêncio)
TRANSMIT_HOLO(poder);         // ERRO: não declarada → 'poder' vira símbolo implícito
TRANSMIT_HOLO(poder + 1);     // nenhum erro repetido
```

Também por isso as comparações e os operadores lógicos sempre devolvem `bool`, mesmo quando os operandos têm erro.

### Coerção int → float

- A única conversão implícita é KYBER_CRYSTAL → BALANCE, porque **alarga** sem perder informação. BALANCE → KYBER_CRYSTAL é erro, porque perderia a parte decimal.
- A mesma regra (`verificar_compatibilidade`) vale nos três lugares em que um valor entra num lugar tipado: **atribuição**, **argumento** e **retorno**.
- Em operações mistas (`int * float`), na divisão `/` (que é sempre real) e em comparações mistas, `anotar_coercoes` marca qual lado é int.
- A coerção não é aplicada pelo semântico: ela é **anotada** na AST em `"Coercoes"` (chaves `Esquerda`, `Direita`, `Valor`, `Argumento N`). O `GeradorTAC.converter()` lê a anotação e emite `int2float`.

```
FORCE_FLOW total = base * taxa;      // base int, taxa float → "Coercoes": {"Esquerda": "int -> float"}
→ t1 = int2float base
  t2 = t1 * taxa
  total = t2
```

### Verificação de retorno

- `BECOME_ONE` fora de função é **erro**: `funcoes_ativas` está vazia.
- **Retorno declarado** (`COUNCIL_ORDER KYBER_CRYSTAL f`): cada `BECOME_ONE` precisa ser compatível.
- **Retorno não declarado:** o primeiro `BECOME_ONE` define o tipo (**inferência**). int e float misturados alargam para float.
- `sempre_retorna(comandos)` confere se todo caminho termina em `BECOME_ONE`. Isso vale para um `BECOME_ONE` direto ou para um if **com** else em que os dois lados retornam. If sem else e for não garantem retorno.
  - Retorno declarado e caminho sem retorno: **ERRO**.
  - Retorno inferido e caminho sem retorno: só **AVISO**.
  - Nenhum `BECOME_ONE`: a função é THE_VOID, e usá-la como valor é erro.
- Comando depois de um `BECOME_ONE` garantido gera o AVISO "código inalcançável".
- Recursão: a função é registrada **antes** de analisar o corpo. Se a chamada recursiva vem antes de qualquer `BECOME_ONE` e o retorno não foi declarado, sai um AVISO de que o tipo ainda não é conhecido.

### Shadowing

Declarar num bloco um nome que já existe fora é **permitido, com AVISO** (`buscar_em_escopos_externos`). No mesmo escopo é **ERRO** de declaração duplicada. No TAC, a variável interna ganha outro nome (`base` → `base_1`) para não sobrescrever a de fora ([testes/semantico_valido.txt](Jedilang/testes/semantico_valido.txt)).

### Avisos (não bloqueiam)

| Aviso | Exemplo |
|---|---|
| Variável/parâmetro nunca lido | `FORCE_FLOW y = soma(x, soma(1, 2));` e `y` não é usado depois |
| Shadowing | `FORCE_FLOW base = 99;` dentro do if, com `base` global |
| Código inalcançável | `TRANSMIT_HOLO("nunca");` depois de `BECOME_ONE` |
| Retorno recursivo ainda não inferido | `contagem(n - 1);` antes do `BECOME_ONE` |
| Nem todos os caminhos retornam (retorno inferido) | função sem tipo com `BECOME_ONE` só dentro de um if |

---

## 4. TAC em detalhe

### Formato

Cada instrução tem no máximo 3 endereços (destino, operando 1, operando 2). Internamente é uma **quádrupla** `InstrucaoTAC(op, dest, arg1, arg2)`.

| Instrução | Quando aparece |
|---|---|
| `x = y op z` | operação binária (`+ - * /`, `> < == !=`, `and or`) |
| `x = y` | cópia (declaração/atribuição) |
| `x = int2float y` | coerção anotada pelo semântico |
| `param x` / `t = call f, n` / `call f, n` | chamada de função (com e sem uso do retorno) |
| `return x` / `return` | `BECOME_ONE` / fim de função sem retorno |
| `.L1:` / `goto .L1` / `ifFalse t goto .L1` | rótulos e saltos (if/for) |
| `print x` / `halt` | `TRANSMIT_HOLO` / fim do código global |

### Pós-ordem e temporários

- Numa expressão, os **filhos são traduzidos antes do pai**, e o pai usa o operando que cada filho devolveu. A forma da árvore já carrega a precedência, então a pós-ordem gera as instruções na ordem certa.
- Cada operação binária ganha um **temporário novo** (`novo_temp()` → `t1`, `t2`, ...), que nunca é reaproveitado. Isso facilita uma otimização ou alocação de registradores depois. `novo_temp()` pula nomes que o usuário já usou.
- Variáveis e literais **não geram instrução**: são usados diretamente como operando.

### `d = (a + b) * c` passo a passo (teste do professor)

Arquivo: [testes/tac_expressoes.txt](Jedilang/testes/tac_expressoes.txt). AST da expressão:

```
DeclaracaoVariavel d
└── OperacaoMatematica '*'
    ├── OperacaoMatematica '+'
    │   ├── a
    │   └── b
    └── c
```

| Passo | Método | O que acontece | Instrução emitida |
|---|---|---|---|
| 1 | `visitar_DeclaracaoVariavel` | visita o valor (o nodo `*`) **antes** de declarar `d` | – |
| 2 | `gerar_binaria('*')` | visita primeiro o filho da esquerda (o nodo `+`) | – |
| 3 | `gerar_binaria('+')` | `a` → devolve `"a"`; `b` → devolve `"b"` (folhas não emitem nada) | – |
| 4 | `gerar_binaria('+')` | sem coerção (tudo int); `novo_temp()` = `t1` | `t1 = a + b` |
| 5 | `gerar_binaria('*')` | o filho da direita `c` devolve `"c"`; `novo_temp()` = `t2` | `t2 = t1 * c` |
| 6 | `visitar_DeclaracaoVariavel` | `declarar("d")` → `"d"` (sem shadowing) | `d = t2` |

TAC completo do arquivo e execução:

```
    a = 5
    b = 3
    c = 2
    t1 = a + b
    t2 = t1 * c
    d = t2
    print d
    halt
📡 [HOLOGRAMA]: 16
```

Sem os parênteses (`a + b * c`), a árvore muda e o TAC também: `t1 = b * c`, `t2 = a + t1`. A cópia `d = t2` é uma ineficiência da estratégia ingênua, e uma propagação de cópias a trocaria por `d = t1 * c`.

### if/else e for: rótulos, ifFalse e goto

O TAC não tem blocos: o controle de fluxo vira **saltos** ([testes/tac_controle.txt](Jedilang/testes/tac_controle.txt)).

```
TRUST_THE_FORCE (n STRONGER_THAN 2) {         t1 = n > 2
    TRANSMIT_HOLO(n);                         ifFalse t1 goto .L1     ← falso: vai para o else
} FEEL_THE_DARK_SIDE {                        print n
    TRANSMIT_HOLO(0);                         goto .L2                ← quem fez o if pula o else
}                                         .L1:
                                              print 0
                                          .L2:

TRAINING_ROUTINE (FORCE_FLOW i = 0;           i = 0                   ← inicialização, uma vez
                  i WEAKER_THAN n;        .L3:                        ← volta aqui a cada iteração
                  i = i + 1) {                t2 = i < n
    TRANSMIT_HOLO(i);                         ifFalse t2 goto .L4     ← falso: sai do laço
}                                             print i
                                              t3 = i + 1              ← passo, depois do corpo
                                              i = t3
                                              goto .L3
                                          .L4:
```

- If sem else: `ifFalse c goto .Lfim`, corpo, `.Lfim:`.
- Os rótulos começam com `.` para nunca colidir com nomes de funções, que também viram rótulos.

### Funções: param, call, return

Layout: **código global → `halt` → funções**. Assim a execução nunca "cai" dentro de uma função ([testes/tac_funcoes.txt](Jedilang/testes/tac_funcoes.txt)):

```
FORCE_FLOW x = soma(2, 3);                    param 2
                                              param 3
                                              t1 = call soma, 2
                                              x = t1
FORCE_FLOW y = soma(x, soma(1, 2));           param x                 ← 1º argumento da externa
                                              param 1                 ← chamada interna inteira
                                              param 2                 ←
                                              t2 = call soma, 2       ←
                                              param t2                ← 2º argumento da externa
                                              t3 = call soma, 2
                                              y = t3
anunciar("fim");                              param "fim"
                                              call anunciar, 1        ← chamada solta: sem temporário
                                              halt
COUNCIL_ORDER KYBER_CRYSTAL soma(...) {   soma:
    BECOME_ONE a + b;                         t4 = a + b
}                                             return t4
COUNCIL_ORDER anunciar(PROPHECY msg) {    anunciar:
    TRANSMIT_HOLO(msg);                       print msg
}                                             return                  ← return implícito
```

- `gerar_chamada()` segue o slide da aula 12: **cada argumento é avaliado e logo emitido com `param`**, da esquerda para a direita. Depois vem `call f, n`.
- `call f, n` consome os **n `param` mais recentes**, como numa pilha. Por isso a chamada interna pode ficar "no meio" dos params da externa.
- Se o corpo não termina em `return`, é emitido um `return` implícito. Isso acontece, por exemplo, quando a função termina num if.

### int2float

Onde o semântico anotou `"Coercoes"`, `converter()` emite `tN = int2float x`. Se o operando é um literal inteiro, não sai instrução: `2` vira `2.0` direto. Exemplos de [testes/semantico_valido.txt](Jedilang/testes/semantico_valido.txt):

```
total = base;          →  t4 = int2float base ; total = t4         (atribuição)
media(base, taxa);     →  t5 = int2float base ; param t5 ; ...     (argumento)
BECOME_ONE (a + b) / 2 →  t9 = a + b ; t10 = t9 / 2.0              (literal: sem instrução)
```

### Do TAC ao assembly MIPS

O `GeradorMIPS` é o **back-end**: transforma o TAC em assembly de um processador real, o MIPS de 32 bits. O arquivo `.asm` gerado roda no simulador **MARS** (programa Java usado nas disciplinas de Arquitetura).

**Estratégia: uma instrução TAC por vez.** Todo nome do TAC (variável ou temporário) mora na **memória**. Para cada instrução TAC: carrega os operandos em registradores, faz a operação e guarda o resultado de volta. É o "gerador de código simples" do livro do Dragão, sem alocação de registradores. O código fica longo, mas cada trecho MIPS vem com a instrução TAC de origem como comentário, então dá para conferir linha a linha.

`d = (a + b) * c` ([testes/tac_expressoes.txt](Jedilang/testes/tac_expressoes.txt) → `tac_expressoes.asm`):

```
TAC              MIPS
a = 5        →   li   $t0, 5            # constante direto no registrador
                 sw   $t0, var_a        # guarda na variável a (seção .data)
t1 = a + b   →   lw   $t0, var_a        # load: memória → registrador
                 lw   $t1, var_b
                 add  $t2, $t0, $t1     # a operação acontece nos registradores
                 sw   $t2, var_t1       # store: registrador → memória
t2 = t1 * c  →   lw   $t0, var_t1 ; lw $t1, var_c ; mul $t2, $t0, $t1 ; sw $t2, var_t2
d = t2       →   lw   $t0, var_t2 ; sw $t0, var_d
print d      →   lw   $a0, var_d ; li $v0, 1 ; syscall        # syscall 1 = imprime int
halt         →   li   $v0, 10 ; syscall                        # syscall 10 = encerra
```

**Registradores usados:** `$t0`–`$t2` para contas com inteiros, `$f0`/`$f2`/`$f4` (coprocessador de ponto flutuante) para floats, `$a0`/`$f12` para o argumento do syscall, `$v0` para o número do syscall e para o valor de retorno, `$sp` (topo da pilha), `$fp` (base do frame da função) e `$ra` (endereço de retorno).

**Os tipos decidem a instrução.** O TAC não guarda tipos, mas o `GeradorTAC` anota o tipo de cada nome (`tipos`), copiado do semântico:

| Tipo | Como fica na memória | `+` vira | `<` vira | `TRANSMIT_HOLO` |
|---|---|---|---|---|
| KYBER_CRYSTAL (int) | inteiro de 32 bits | `add` | `slt` | syscall 1 |
| BALANCE (float) | float de precisão simples | `add.s` (em `$f0`...) | `c.lt.s` + `bc1t` | syscall 2 |
| PROPHECY (string) | endereço do texto (`.asciiz`) | `jal _concat` | – | syscall 4 |
| DESTINY (bool) | 1 ou 0 | – | – | imprime `True`/`False` |

`int2float` vira `mtc1` (move o int para o coprocessador) + `cvt.s.w` (converte). Os literais float e string vão para a seção `.data` (`_float1: .float 2.5`, `_texto1: .asciiz "Yoda"`), porque o MIPS não tem como colocar um float direto num registrador.

**Controle de fluxo:** os rótulos `.L1` viram `L1:`, `goto .L1` vira `j L1` e `ifFalse t goto .L1` vira `lw $t0, t ; beq $t0, $zero, L1` (falso é 0).

**Funções: o registro de ativação (frame).** Os nomes de uma função não podem ficar na seção `.data`: na recursão, cada `fatorial(n)` precisa do próprio `n`. Por isso cada chamada monta um **frame na pilha**:

```
param v      →  empilha v:  addi $sp, $sp, -4 ; sw $t0, 0($sp)
call f, n    →  jal fn_f    (pula para f e guarda o endereço de volta em $ra)
                addi $sp, $sp, 4*n          (desempilha os argumentos)
                t = $v0                     (o retorno chega em $v0)

fn_f:  (prólogo)  salva $ra e o $fp antigo na pilha, $fp = $sp, reserva espaço para as locais
       return v → $v0 = v ; j fn_f_fim
fn_f_fim: (epílogo) $sp = $fp, restaura $fp e $ra, jr $ra (volta para quem chamou)

       endereço         conteúdo
       $fp + 8 + 4(n-i) parâmetro i (o último empilhado fica mais perto)
       $fp + 4          $ra salvo
       $fp + 0          $fp de quem chamou
       $fp - 4, -8...   locais e temporários da função
```

Trecho de `fatorial` ([testes/semantico_valido_funcoes.txt](Jedilang/testes/semantico_valido_funcoes.txt)): o parâmetro `n` está em `8($fp)` e os temporários em `-4($fp)`, `-8($fp)`...

```
                                    # TAC: t9 = n - 1
    lw   $t0, 8($fp)
    li   $t1, 1
    sub  $t2, $t0, $t1
    sw   $t2, -8($fp)
                                    # TAC: param t9
    lw   $t0, -8($fp)
    addi $sp, $sp, -4
    sw   $t0, 0($sp)
                                    # TAC: t10 = call fatorial, 1
    jal  fn_fatorial                # a chamada interna monta OUTRO frame, com outro n
    addi $sp, $sp, 4
    sw   $v0, -12($fp)
```

**Strings:** `"Mestre " + nome` chama a sub-rotina `_concat`, que aloca memória nova com o syscall 9 (`sbrk`) e copia os dois textos. `==`/`!=` entre strings chamam `_str_iguais`, que compara byte a byte. As duas só entram no `.asm` quando o programa usa.

**Como rodar no MARS:** abrir o `.asm` (File → Open), montar (Run → Assemble, F3) e executar (Run → Go, F5). A saída aparece no painel *Run I/O*. Pela linha de comando: `java -jar Mars4_5.jar nc Jedilang/testes/tac_expressoes.asm` (`nc` = sem o aviso de copyright).

---

## 5. Roteiro de apresentação (10 minutos)

Sugestão de divisão: quem fez cada parte apresenta (Luiz: fases 1 a 3; Maria: fases 4 e 5).

**Preparação** (no terminal do VS Code, na raiz do repositório):

```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8   # garante acentos e o 📡 ao cortar a saída
```

A saída completa termina com a AST em JSON, que é longa. Para mostrar só o início, use `| Select-Object -First N`, com o N indicado em cada passo.

| Tempo | O que mostrar | Arquivo / comando |
|---|---|---|
| 0:00 – 1:00 | **A linguagem:** tema, palavras-chave e tipos (KYBER_CRYSTAL, BALANCE, PROPHECY, DESTINY, THE_VOID). Mostrar o cabeçalho do `Jedilang.py` ou o `pergaminho_do_jedi.txt`. | [Jedilang/Jedilang.py](Jedilang/Jedilang.py) (topo) |
| 1:00 – 2:00 | **Arquitetura:** as 5 fases, o fluxo de dados e o relatório único de diagnósticos, com as portas entre as fases. | diagrama da seção 1 deste arquivo |
| 2:00 – 3:30 | **Léxico + sintático:** 5 erros de uma vez, modo pânico, lacunas léxicas e "Análise semântica não executada". Mostrar a gramática no início da seção 2. | `python Jedilang/Jedilang.py Jedilang/testes/sintatico_erros.txt \| Select-Object -First 22` |
| 3:30 – 5:30 | **Semântico:** 23 erros e 7 avisos numa passada só. Apontar a ausência de cascata (`y = x + 1`, `poder + 1`, `voar(2)`), os erros de função e os avisos. Rolar até a tabela de símbolos no fim para mostrar os escopos. | `python Jedilang/Jedilang.py Jedilang/testes/semantico_erros.txt` |
| | Programa correto: 1 aviso (shadowing), coerções `int2float`, `base_1` no TAC. | `python Jedilang/Jedilang.py Jedilang/testes/semantico_valido.txt \| Select-Object -First 58` |
| 5:30 – 8:00 | **TAC:** o teste do slide, `d = (a + b) * c`, explicado em pós-ordem (seção 4 deste arquivo). | `python Jedilang/Jedilang.py Jedilang/testes/tac_expressoes.txt \| Select-Object -First 17` |
| | if/else e for com rótulos, `ifFalse` e `goto`. | `python Jedilang/Jedilang.py Jedilang/testes/tac_controle.txt \| Select-Object -First 30` |
| | Funções: `param`/`call`/`return`, chamada aninhada e chamada solta. | `python Jedilang/Jedilang.py Jedilang/testes/tac_funcoes.txt \| Select-Object -First 32` |
| | **Assembly MIPS:** o mesmo `d = (a + b) * c` virando load/add/mul/store; depois o frame de `fatorial` (seção 4, "Do TAC ao assembly MIPS"). | `python Jedilang/Jedilang.py Jedilang/testes/tac_expressoes.txt \| Select-Object -First 62` |
| 8:00 – 9:00 | **Execução:** recursão e chamadas em expressões (`RetornoFuncao`), imprime 120.5. | `python Jedilang/Jedilang.py Jedilang/testes/semantico_valido_funcoes.txt \| Select-Object -First 41` |
| 9:00 – 10:00 | **Fechamento:** limitações (seção 7) e próximo passo (alocação de registradores e otimização do TAC). Abrir para perguntas. | – |

Dicas:

- Não rode o `codigo.txt` sem explicar antes que ele tem 3 erros semânticos (ver a seção 7).
- Se o tempo apertar, corte o `semantico_valido.txt` e o `tac_controle.txt`: o essencial é sintático → semântico com erros → TAC do slide → funções.

---

## 6. 15 perguntas prováveis

**1. Por que LL(1)?**
Porque dá para escrever o parser à mão, com um método por regra (descida recursiva), em tempo linear e sem backtracking. O parser sempre sabe o que espera a seguir, então as mensagens de erro são precisas ("Esperava ';'") e o modo pânico tem um lugar natural. A JediLang foi pensada para isso: cada comando começa com uma palavra-chave diferente. O único ponto com prefixo comum (`ID (` chamada × `ID =` atribuição) é resolvido por fatoração à esquerda. LR/LALR (yacc/bison) aceitam mais gramáticas, mas exigem gerador e tabelas e dão mensagens de erro piores.

**2. Como funciona a recuperação em modo pânico?**
Ao achar um erro, o método `parse_*` lança `ErroCompilacao`. O `parse_StatementList` captura a exceção, registra o erro e chama `sincronizar()`, que descarta tokens até um ponto seguro. `;` é consumido (fim do comando ruim). `}` e as palavras de `INICIO_COMANDO` não são consumidos, porque começam o que vem a seguir. Há também uma garantia de progresso (`pos += 1` se nada foi consumido) e a supressão de erros causados por um erro léxico (as `lacunas`).

**3. Por que o semântico só roda sem erro sintático?**
Porque o modo pânico **descarta comandos**, e a AST fica incompleta. Em `sintatico_erros.txt`, a declaração `FORCE_FLOW a = 1` (sem `;`) é descartada. Se o semântico rodasse, `TRANSMIT_HOLO(a);` na linha 3 daria um falso "variável 'a' não declarada". Um erro de verdade viraria vários erros falsos.

**4. Por que em `soma(x, soma(1, 2))` o `param x` sai antes da chamada interna?**
Porque `gerar_chamada()` segue o esquema do slide da aula 12: avalia cada argumento **da esquerda para a direita e emite o `param` logo em seguida**. O 1º argumento, `x`, é uma variável que não gera código, então `param x` sai na hora. O código do 2º argumento é a chamada interna inteira (`param 1`, `param 2`, `t2 = call soma, 2`), seguida de `param t2`. Está correto porque `call f, n` consome os n params mais recentes, como uma pilha: a interna usa 1 e 2, e a externa fica com `x` e `t2`. A alternativa do livro do Dragão é avaliar todos os argumentos em temporários primeiro e emitir os params juntos, logo antes do `call`.

**5. Como o TAC vira código de máquina?**
Pelo **back-end**, que o `GeradorMIPS` implementa na versão mais simples (seção 4, "Do TAC ao assembly MIPS"). As três tarefas de um back-end:
- **Seleção de instruções:** cada instrução TAC vira uma ou mais instruções da máquina. `int2float` vira uma instrução de conversão, `print` vira uma chamada a uma rotina como `printf`, `halt` vira a saída do programa.
- **Alocação de registradores:** decidir quais variáveis e temporários ficam em registradores. Como há poucos, os demais vão para a memória (*spill*). As técnicas usuais são coloração de grafo e *linear scan*.
- **Organização da memória e convenção de chamada:** globais na área de dados, parâmetros e locais no registro de ativação na pilha. `param` vira push ou registrador de argumento, `call` salva o endereço de retorno e salta, `return` devolve o valor num registrador combinado.

O `GeradorMIPS` faz seleção de instruções e convenção de chamada, mas **não** faz alocação de registradores: usa a **estratégia ingênua**. Para cada instrução, carrega os operandos da memória em registradores, opera e guarda o resultado de volta na memória. Ela é correta, mas lenta (é exatamente o que sai em `tac_expressoes.asm`):

```
t1 = a + b   →  LOAD R1, a ; LOAD R2, b ; ADD R1, R1, R2 ; STORE t1, R1
t2 = t1 * c  →  LOAD R1, t1 ; LOAD R2, c ; MUL R1, R1, R2 ; STORE t2, R1
d = t2       →  LOAD R1, t2 ; STORE d, R1                       (10 instruções)
```

Com alocação de registradores, `t1` e `t2` nunca vão para a memória: `LOAD R1,a ; LOAD R2,b ; ADD R1,R1,R2 ; LOAD R2,c ; MUL R1,R1,R2 ; STORE d,R1` (6 instruções). Antes disso, ainda dá para otimizar o próprio TAC: dobra de constantes, propagação de cópias, eliminação de código morto.

**6. Como o léxico sabe que `FORCE_FLOW` é palavra-chave e não identificador?**
O dicionário `tokens` é testado **em ordem** com `re.fullmatch`, e `TOKEN_CHAVE` vem antes de `TOKEN_IDENTIFIER`. Por ser full match, um nome que só *começa* com uma palavra-chave (`FEEL_THE_DARK_SIDEcl`) vira identificador.

**7. Como a precedência e a associatividade são garantidas?**
Pela própria gramática: um nível por precedência (`Expr` → `RelExpr` → `MathExpr` → `Term` → `Primary`), e o nível mais fundo prende mais. A associatividade à esquerda vem do laço `while`, que pendura o nodo anterior à esquerda do novo operador. Os parênteses voltam ao nível mais baixo (`parse_Expr`).

**8. Como a tabela de símbolos lida com escopos?**
Com uma pilha de tabelas hash (`TabelaSimbolos.pilha`). Entrar num bloco empilha e sair desempilha. A busca vai do topo para o global. A declaração só procura conflito no escopo atual: no mesmo escopo é erro, num escopo externo é aviso de shadowing.

**9. O que é o tipo "erro"?**
É o tipo dado a uma expressão que já deu erro. Ele é compatível com qualquer coisa, então o erro aparece **uma vez** e não se espalha. Exemplo: `x = nome * 2` dá erro, e depois `y = x + 1` não gera erro novo. Nomes não declarados viram símbolos implícitos com esse tipo.

**10. Quais conversões implícitas existem? Por quê?**
Só int → float, porque é um alargamento e não perde informação. A conversão é anotada na AST (`"Coercoes"`) e vira `int2float` no TAC. float → int é proibido porque perderia a parte decimal. Também não existe "número vira booleano" como em C: `TRUST_THE_FORCE (vidas)` é erro.

**11. Como o compilador sabe que "nem todos os caminhos retornam"?**
Com `sempre_retorna()`, uma análise conservadora: só garante retorno um `BECOME_ONE` direto, ou um if **com** else em que os dois lados garantem. Um if sem else pode não executar, e um for pode rodar zero vezes. Com retorno declarado, a falha é erro. Com retorno inferido, é aviso.

**12. Como funciona a recursão?**
No semântico, a função é inserida na tabela **antes** de analisar o corpo, então o nome já existe na chamada recursiva. No interpretador, `chamar_funcao` avalia os argumentos com os valores atuais e roda o corpo com a pilha `[global, parâmetros]`; no `finally`, a pilha de quem chamou (com o `n` dele) volta. O `BECOME_ONE` lança `RetornoFuncao`, que sai de dentro de if e for até `chamar_funcao`. No TAC, a recursão é só um `call fatorial, 1` dentro do próprio rótulo `fatorial:`.

**13. Por que um temporário novo para cada operação?**
Porque é simples e correto: cada valor intermediário tem um nome único, atribuído uma vez só (parecido com SSA). Isso facilita otimizações. Reaproveitar espaço é trabalho da alocação de registradores, que percebe quando um temporário "morreu".

**14. Por que o interpretador executa a AST, e não o TAC?**
O interpretador já existia antes do TAC e percorre a AST decorada, como um *tree-walking interpreter*. O TAC é a representação intermediária, e quem o consome é o `GeradorMIPS`, que gera o assembly. É o assembly, e não o TAC, que roda numa máquina (no simulador MARS). As saídas do interpretador e do assembly foram comparadas em todos os testes e são iguais.

**15. Como o shadowing é tratado em cada fase?**
O semântico permite, com aviso. O TAC é uma lista plana, sem blocos, e por isso renomeia a variável interna (`declarar()` em `GeradorTAC`: `base` → `base_1`). O interpretador cria a variável interna no escopo do topo da sua pilha (`declarar`), então a de fora não é tocada e volta a valer quando o bloco termina.

---

## 7. Limitações conhecidas

1. **`codigo.txt` tem 3 erros semânticos** e por isso não executa. Erros, todos legítimos:
   - linha 8: `status EQUALS_THE_BALANCE LIGHT`, mas o parâmetro `status` é PROPHECY (string) comparado com DESTINY (bool);
   - linha 10: `FEEL_THE_DARK_SIDEcl` é um erro de digitação, lido como identificador não declarado;
   - linha 16: `soma(aura, status)` passa o `status` global, que é DESTINY, para um parâmetro PROPHECY.

   Ele também gera 2 avisos de shadowing: os parâmetros `aura` e `status` ocultam as globais.
2. **`TOKEN_TIPO_DADO` não é usado** pelo parser, uma sobra de versão anterior. Efeito colateral: `string`, `int` e `float` viram palavras reservadas, e `FORCE_FLOW int = 2;` dá erro sintático.
3. **A checagem de tipo em tempo de execução do interpretador nunca dispara.** Em `chamar_funcao`, ela compara o tipo do parâmetro com `"int"`, `"float"` e `"string"`, mas o tipo guardado é a palavra da linguagem (`"KYBER_CRYSTAL"`...). Na prática, quem verifica os argumentos é o semântico.
4. **ALLIANCE e DIVIDED têm a mesma precedência**, com associatividade à esquerda: `LIGHT DIVIDED LIGHT ALLIANCE DARK` = `(LIGHT or LIGHT) and DARK` = `False`. Em C/Python, `and` prende mais, e o resultado seria `True`.
5. **Palavras reservadas sem regra na gramática:** `LIGHTSABER_DUEL` (while), `COMM_RECEIVE` (input) e `HOLOCRON` (class) são reconhecidas pelo léxico, mas o parser responde "Comando não reconhecido".
6. **Falta sintaxe básica:** não existe menos unário (`-1` é erro; use `0 - 1`), nem `>` ou `<` como símbolos. Float precisa de dígitos dos dois lados do ponto (`2.5`, não `.5`) e strings não têm sequências de escape.
7. **Divisão por zero só é detectada com literal** (`x / 0`). Com variável, o Python lança `ZeroDivisionError` na execução. O `except` do main captura e imprime "construção ainda não suportada na execução (ZeroDivisionError...)", uma mensagem enganosa que sobrou da época em que o interpretador era incompleto.
8. **Passada única:** uma função precisa ser declarada antes de ser chamada, e não há recursão mútua.
9. **`BECOME_ONE` exige expressão.** Não existe `BECOME_ONE;` para sair de uma função THE_VOID.
10. **`TRANSMIT_HOLO` de DESTINY imprime `True`/`False`**, a representação do Python, e não `LIGHT`/`DARK`.
11. **O TAC não é otimizado e o assembly não tem alocação de registradores:** nenhum temporário é reaproveitado, e todo valor vai e volta da memória a cada instrução (código correto, mas longo).
12. **O assembly usa float de precisão simples** (32 bits), enquanto o interpretador usa o float do Python (64 bits). Números com muitas casas decimais podem ser impressos diferentes nos dois.
13. **O assembly não verifica erros em tempo de execução:** divisão de float por zero dá `Infinity`/`NaN`, e uma recursão infinita estoura a pilha sem mensagem.
14. **A convenção de chamada é própria e simplificada:** todos os argumentos vão pela pilha (a convenção oficial do MIPS usa `$a0`–`$a3`) e o retorno, até de float, vem em `$v0` (a oficial usa `$f0` para float). Funciona porque todo o código é gerado pelo mesmo compilador.
