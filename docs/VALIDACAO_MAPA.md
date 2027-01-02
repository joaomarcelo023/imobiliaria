# Validação do mapa V1

Antes da alteração, passaram 33 testes do projeto. Depois da integração, passaram 40 testes, incluindo as suítes de navegador do painel, pesquisa e mapa. Ambiente Windows, Python 3.12.14, Django 5.2.20, SQLite e Chrome 159 via Playwright. O teste JS usa Node apenas no desenvolvimento.

~~~powershell
python -m pip install playwright
$env:TESTAR_PAINEL="1"
$env:CAPTURAR="1"
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
node tests/mapa.mjs
~~~

Use um ambiente de desenvolvimento com Chrome instalado. CAPTURAR grava imagens dos testes do mapa. Testes criam dados fictícios e usam diretórios de mídia temporários. No pacote extraído em diretório independente, execute migrate, seed_demo, mapa_demo e verificar no ambiente de demonstração. Para simulação de implantação, use outro banco vazio e variáveis temporárias de produção, execute migrate, seed_demo --base, dicionario, collectstatic --noinput e check --deploy. Não leve exemplos para o site real.

## Resultados

- A amostra independente usa sete anúncios públicos e um suspenso. A, B, C, D e E aparecem na exploração. O raio de 250 m contém A, o de 500 m contém A e B, e o de 1 km contém A, B, C e D. E é regional. F é oculto e H não tem coordenadas. Apenas A tem aluguel, sem duplicação ou mistura com o teto de compra.
- A posição privada de B mudou sem alterar a resposta da consulta. A retirada da autorização do condomínio removeu C e D. Foram exercitados CSRF, filtros, aliases, referências desativadas, revisão, dados inválidos e limites. Python e JavaScript usam o mesmo raio terrestre de 6.371.000 m. As duas implementações foram comparadas à mesma série de distâncias meridianas conhecidas, com tolerância de 0,000001 m.
- A navegação conferiu GPS simulado, recusa, cancelamento, tempo esgotado, resposta tardia, troca por referência, cartões, favoritos, dois imóveis no mesmo ponto, mudança de raio, filtros, congelamento de área, painel móvel, modos de lista, falhas de tiles e da API, acesso sem JS e edição administrativa por clique e teclado. A validação bloqueou mudança sem nova autorização. Foi verificado o Referer de origem enviado a imagens interceptadas. Não houve teste de permissão física nem validação do cache real do servidor público.
- A suíte ampliada expôs uma suposição anterior dos testes de painel sobre chaves primárias fixas. Os testes agora obtêm os IDs da base de teste. A revisão também corrigiu um campo automático exibido no admin de condomínio e um estilo global de SVG que interferia no raio.
- Na execução completa, com oito imóveis de controle, o endpoint de pontos usou 10 consultas SQL, 972 bytes e 5,88 ms. A contagem usou 11 consultas, 187 bytes e 6,18 ms. Cinco cards usaram 12 consultas, 6.505 bytes e 7,71 ms. São observações locais de uma execução com o cliente de teste, sem rede externa. Não representam uma meta de produção.

## Inspeção visual

A página pública de referência foi consultada em 1.350 × 920 e 390 × 920, sem permissão de localização. Foram observados a barra clara, a lista à esquerda, a ação de localização, raios, preços e grupos. A cartografia da referência não foi usada. A adaptação conserva os componentes do portal, retira os avatares e oferece painel móvel com comandos acessíveis. As imagens desta entrega usam anúncios sintéticos e uma malha local marcada como base de teste. Essa malha não aparece no site em uso.

[Home](capturas/mapa-home.jpg) · [Proximidade](capturas/mapa-perto.jpg) · [360 px](capturas/mapa-360.jpg) · [390 px](capturas/mapa-390.jpg) · [768 px](capturas/mapa-768.jpg) · [1024 px](capturas/mapa-1024.jpg) · [1350 px](capturas/mapa-1350.jpg) · [1440 px](capturas/mapa-1440.jpg)

[Referência](capturas/mapa-referencia.jpg) · [Grupo](capturas/mapa-grupo.jpg) · [Prévia](capturas/mapa-individual.jpg) · [Seleção](capturas/mapa-ativo.jpg) · [Lista expandida](capturas/mapa-expandido.jpg) · [Filtro](capturas/mapa-filtro.jpg) · [Permissão negada](capturas/mapa-negado.jpg) · [Editor](capturas/mapa-admin.jpg)

## Revisão após implantação

Teste no Safari do iPhone e no Chrome Android físicos. Confira rolagem da home antes de ativar o mapa, arraste vertical do painel, troca de orientação, teclado, ampliação de texto, seleção de um ponto manual e uso com GPS impreciso. Verifique também links compartilhados, voltar da ficha, lotes com mais de 24 cartões e alteração simultânea de oferta. Estes cenários não tiveram cobertura integral. A camada pública deve ser verificada com uma única navegação manual normal por HTTPS, sem tráfego automatizado, observando crédito, Referer e cache. PostgreSQL e o ambiente PythonAnywhere real não fizeram parte da execução local.

