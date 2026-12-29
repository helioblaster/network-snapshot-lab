# Network Snapshot Lab

Projeto de estudo desenvolvido com assistência de IA.

Base de estudo para praticar, reproduzir, modificar e explicar. Não é experiência profissional, projeto da empresa nem trabalho autoral independente. Dados exclusivamente sintéticos: IPv4 das faixas de documentação e nomes .example. **O programa não realiza ping, scan, captura, consulta DNS, requisição DHCP ou acesso a qualquer rede.**

## Como executar
Python 3.10+, biblioteca padrão, sem instalar dependências.

```bash
python diagnose.py fixtures/lab.json
python -m unittest discover -s tests -v
```

O JSON contém contagem por código, escopo, explicação e evidência. Por exemplo, uma máscara divergente não prova sozinha uma indisponibilidade. Uma resposta DNS ausente ou divergente não prova que o resolver está inoperante. Códigos são pistas independentes; várias pistas podem compartilhar uma causa. Exit status 2 sinaliza arquivo inválido; 0 informa análise concluída, mesmo com divergências.

## Cenário e raciocínio
O plano separa dois segmentos /26, com redes 192.0.2.0 e 192.0.2.64; o primeiro termina em 192.0.2.63 (broadcast). Compare o plano de gateway, máscara, IP e lista de resolvers com snapshots de terminais. O terminal-a está coerente; o terminal-b possui divergência de máscara, gateway, DNS, lease e resposta DNS, além do IP repetido. O terminal-c registra gateway fora da sua rede. Neste cenário o gateway incorreto do terminal-b está na rede da máscara *observada* /25: isso é importante para não confundir as duas regras.

A referência DNS é um cadastro sintético de endereços A. Compara conjuntos de respostas; ordem de resolvers é comparada separadamente. O lease é somente uma observação de IP e gateway, sem relógio/validade.

## Limites
O detector só cobre LANs IPv4 comuns /0 a /30 (sem /31, /32, IPv6 ou contextos VRF); assume segmentos do plano no mesmo espaço de endereçamento. Não conhece roteamento, NAT, firewall, DNS split-horizon, DNS dinâmico, VLANs físicas ou estado atual de equipamentos. Duplicidade é uma divergência no snapshot de um mesmo segmento; snapshots reais de tempos distintos não provariam simultaneidade. O relatório é explicável, não uma conclusão de causa-raiz.

## Exercícios de estudo
1. Monte uma topologia sintética /27 e descreva rede, broadcast e primeiro/último IP.
2. Adicione testes de colisão entre dois segmentos sobrepostos, IP fora da máscara e gateway na borda.
3. Modele timestamps sintéticos de lease e snapshots; não conclua conflito quando não houver sobreposição temporal. Escreva casos contraditórios.
4. Adicione contexto de roteamento fictício para distinguir segmentos com CIDR sobreposto e explique quando sobreposição é válida.
5. Gere resumo em Markdown para equipe de suporte com hipóteses priorizadas e dados ainda ausentes, sem usar rede.
