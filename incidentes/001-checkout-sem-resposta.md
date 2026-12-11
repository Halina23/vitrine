# Incidente 001: checkout sem resposta

- **Data:** 11/12/2026
- **Status:** resolvido
- **Severidade:** P1 (nenhum cliente consegue comprar)

## Cenário
Uma colega do time de plataforma aplicou uma mudança para "padronizar as labels" da Vitrine.
Minutos depois, o suporte avisou que a página da loja não abre.
O painel mostra os 3 pods do checkout em Running, sem restarts novos.

## Quem foi afetado
Todos os clientes: ninguém consegue abrir o checkout.

## O que eu espero ver
Os pods parecem saudáveis, então o problema deve estar no caminho entre o cliente
e os pods (Service, labels, endpoints), e não na aplicação em si.

## Linha do tempo
- 13:37: mudança da colega aplicada no cluster (selector do Service alterado)
- 13:37: curl interno falha: "Failed to connect to checkout port 80"
- 13:40: commit 0a9336b da colega registrado no Git
- 13:52: pods do checkout Running 1/1: a aplicação está saudável
- 13:52: EndpointSlice do Service checkout <unset>: nenhum pod atrás do Service
- 13:52: selector do Service procura app.kubernetes.io/name=checkout; nenhum pod tem essa label
- 13:58: git show 0a9336b confirma que o commit trocou o selector de app=checkout para app.kubernetes.io/name=checkout
- 14:07: git revert do 0a9336b; selector de volta para app=checkout
- 14:13: EndpointSlice com 3 IPs; curl interno retorna 200. Loja no ar

## Causa raiz
- O selector do Service checkout foi alterado para uma label que os pods não têm.
- Sem pods correspondentes, o EndpointSlice ficou vazio e o tráfego não tinha destino

## Correção
- Mitigação: git revert do commit 0a9336b, aplicado com kubectl apply. O selector voltou para app=checkout.
- Sem mudanças nos pods: a aplicação nunca esteve com problema.

## Impacto
- Cerca de 36 minutos de checkout fora do ar (13:37 a 14:13).
- Com SLO de 99,9% (43,2 min/mês), o incidente consumiu cerca de 83% do error budget mensal.

## Lições
- Selector e labels são os dois lados de uma ligação: mudar só um lado quebra o tráfego, mesmo com os dois arquivos válidos.
- O dry-run e o apply não pegam esse erro, porque o YAML está correto. Só uma verificação depois do deploy (endpoints preenchidos + curl) mostra o problema.
- Para padronizar labels com segurança: primeiro acrescentar a label nova nos pods (no template do Deployment), esperar o rollout, e só então trocar o selector do Service.
- Revert pelo Git, em vez de corrigir na mão no cluster, mantém o histórico completo: a mudança, o erro e a correção.
- 15 minutos entre o sintoma e o início da investigação: sem alerta, o tempo até perceber o problema é a maior parte da indisponibilidade.

## Ações (com dono e prazo)
- Smoke test depois de todo deploy (endpoints + curl), na pipeline da fase 5. Dono: Halina. Prazo: fase 5.
- Alerta para Service sem endpoints, na fase 6. Dono: Halina. Prazo: fase 6.

