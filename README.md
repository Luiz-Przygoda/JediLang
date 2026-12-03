# JediLang

Linguagem de programação temática de Star Wars, com compilador escrito em Python, desenvolvida para a disciplina de Compiladores.

📚 **Material de estudo:** [ESTUDO.md](ESTUDO.md) explica cada fase em detalhe, o TAC de `d = (a + b) * c` passo a passo, o roteiro da apresentação e as perguntas prováveis.

O compilador ([Jedilang/Jedilang.py](Jedilang/Jedilang.py)) passa por seis fases:

1. **Análise léxica**: gera tokens com linha e coluna.
2. **Análise sintática**: parser LL(1) que monta a AST e se recupera de erros em modo pânico.
3. **Análise semântica**: tabela de símbolos com escopos aninhados (pilha de tabelas hash) e verificações de declarações, tipos, coerções e funções, usando o padrão Visitor.
4. **Geração de código intermediário (TAC)**: percorre a AST em pós-ordem e emite instruções de três endereços (`x = y op z`) com temporários `t1, t2, ...`, rótulos e saltos para `if`/`for`, e `param`/`call`/`return` para funções. Só roda quando não há erros.
5. **Geração de código final (assembly MIPS)**: traduz cada instrução TAC para MIPS (load, operação, store), com variáveis globais na seção `.data` e um frame na pilha para cada chamada de função. O assembly é impresso e salvo num `.asm` ao lado do arquivo-fonte.
6. **Interpretador**: executa a AST, só quando não há erros.

## Como executar

```bash
python Jedilang/Jedilang.py                                # usa Jedilang/codigo.txt
python Jedilang/Jedilang.py testes/semantico_erros.txt     # ou qualquer outro arquivo
```

O caminho é procurado a partir da pasta atual e, se não for encontrado, a partir da pasta do `Jedilang.py`.

Para programas sem erros, o assembly MIPS é salvo ao lado do arquivo (`testes/tac_expressoes.txt` gera `testes/tac_expressoes.asm`). Ele roda no simulador [MARS](https://courses.missouristate.edu/kenvollmar/mars/): abra o `.asm`, monte com F3 e execute com F5, ou use `java -jar Mars4_5.jar nc arquivo.asm`.

## Exemplo

```
FORCE_FLOW aura = 2 + 2 * 4;
COUNCIL_ORDER KYBER_CRYSTAL dobro(KYBER_CRYSTAL n) {
    BECOME_ONE n * 2;
}
TRANSMIT_HOLO(aura);
```

O dicionário completo da linguagem está em [Jedilang/pergaminho_do_jedi.txt](Jedilang/pergaminho_do_jedi.txt).

## Testes

| Arquivo | O que demonstra |
|---|---|
| `Jedilang/testes/semantico_valido.txt` | Programa correto: compila e executa |
| `Jedilang/testes/semantico_valido_funcoes.txt` | `DESTINY`, recursão e chamadas em expressões |
| `Jedilang/testes/semantico_erros.txt` | Todos os erros semânticos relatados em uma única passada |
| `Jedilang/testes/sintatico_erros.txt` | Recuperação de erros sintáticos e léxicos |
| `Jedilang/testes/tac_expressoes.txt` | TAC de `d = (a + b) * c` (teste do slide) |
| `Jedilang/testes/tac_funcoes.txt` | TAC de funções: rótulo, `param`, `call`, `return` e chamada aninhada |
| `Jedilang/testes/tac_controle.txt` | TAC de `if/else` e `for`: rótulos, `ifFalse` e `goto` |
| `Jedilang/testes/interpretador_escopos.txt` | Escopos na execução: shadowing num bloco não altera a variável de fora |
