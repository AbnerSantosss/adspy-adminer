"""Produtos digitais (plano v7): acha anúncios que viram ebook só modelando o criativo.

- `classify`: classificador puro (sem banco) que diz se o criativo vende um produto digital
  (`origin="digital"`) ou se o ângulo dele cabe num ebook (`origin="angulo"`).
- `tasks`: tarefa `digital_classify`, em lotes, que grava em `creative_digital`.

Ver [[plano-v7-escalando-e-digitais]].
"""
