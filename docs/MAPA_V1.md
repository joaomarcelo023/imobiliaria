# Imóveis no mapa

A página /mapa/ e a faixa da home reutilizam o catálogo, as fotos, os favoritos, a busca e as ofertas existentes. Para publicar posições veja o [manual da administradora](ADMIN_MAPA.md). Há também um [relatório de testes](VALIDACAO_MAPA.md).

## Instalação local no Windows

Em PowerShell, na pasta que contém manage.py, use Python 3.12. O atalho Iniciar.cmd já prepara a demonstração. Os comandos equivalentes para uma instalação local nova usam o banco de exemplos separado.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PRODUCAO="0"
$env:DEMO="1"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py dicionario
.\.venv\Scripts\python.exe manage.py mapa_demo
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
~~~

Use createsuperuser somente se não tiver conta nessa base. Abra [home](http://127.0.0.1:8000/), [mapa](http://127.0.0.1:8000/mapa/), [exemplo de referência fictícia](http://127.0.0.1:8000/mapa/?referencia=praca-demo&raio=1000) ou [carteira](http://127.0.0.1:8000/painel/mapa/). O comando mapa_demo exige DEMO ativo e produção desligada. Repetir a carga não redefine posições já preparadas. Não leve o banco de exemplo para o servidor.

## Atualização do site existente por Git

Antes de enviar, confira os arquivos em git status e git diff --cached. Inclua a sequência completa de migrações da demonstração, pesquisa e mapa. Deixe fora .env, bancos e uploads. O domínio e a identidade são os configurados na instalação.

~~~powershell
git status --short
git add README.md Iniciar.cmd config portal templates static tests docs
git diff --cached --stat
git commit -m "Integra mapa, pesquisa e visibilidade dos imóveis de demonstração"
git push origin main
~~~

No Bash do PythonAnywhere, entre em uma janela de manutenção. Verifique que não há alterações locais pendentes no servidor e que há espaço disponível para o backup. Se houver diferenças, guarde-as e resolva antes de atualizar.

~~~bash
cd ~/Serra
source ~/.venvs/serra/bin/activate
git status --short
umask 077
copia="$HOME/serra-antes-mapa-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$copia"
git rev-parse HEAD > "$copia/revisao"
cp .env "$copia/"
if [ -d media ]; then cp -a media "$copia/"; fi
if [ -f db.sqlite3 ]; then python -c 'import sqlite3,sys; sqlite3.connect("db.sqlite3").backup(sqlite3.connect(sys.argv[1]))' "$copia/db.sqlite3"; fi
~~~

A cópia SQLite só cobre o banco local. Se usa PostgreSQL, faça o backup do banco ativo com as informações já contratadas em Databases. Com as variáveis PGHOST, PGPORT, PGUSER e PGDATABASE exportadas na sessão, use pg_dump -Fc -f "$copia/serra.dump" e confira com pg_restore -l "$copia/serra.dump". Proteja os backups. As coordenadas internas fazem parte deles.

Após conferir a cópia, na mesma sessão, execute a atualização abaixo. Preserve o .env atual com HOST=nivea.pythonanywhere.com, PRODUCAO=1, DEMO=0 e a chave já configurada. Não execute seed_demo ou mapa_demo no site real.

~~~bash
git pull --ff-only origin main &&
python -m pip install -r requirements.txt &&
python manage.py migrate &&
python manage.py dicionario &&
python manage.py collectstatic --noinput &&
python manage.py check &&
python manage.py check --deploy
~~~

Na aba Web mantenha Python 3.12, virtualenv /home/nivea/.venvs/serra, diretório /home/nivea/Serra e os mapeamentos /static/ para /home/nivea/Serra/public e /media/ para /home/nivea/Serra/media. Não mapeie a raiz do projeto. Preserve o WSGI que já funciona. O trecho mínimo para uma instalação nova é

~~~python
import os, sys
sys.path.insert(0, "/home/nivea/Serra")
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
~~~

Clique em **Reload**. Use HTTPS e confira o certificado, o redirecionamento e o Error log. O alerta W004 existente indica HSTS não configurado. Antes de ativar HSTS, valide todo o domínio em HTTPS. A aplicação permite geolocation=(self) na home e na página do mapa. Outros caminhos continuam bloqueados. Teste uma permissão aceita e uma negada. No navegador inspecione uma requisição de imagem do mapa e confirme Referer limitado à origem, cache HTTP padrão e atribuição visível. Publique uma posição revisada em /painel/mapa/ e confira em /mapa/. Até haver aprovações é normal ver zero no mapa.

### Reversão

Para uma falha na cartografia, prefira alterar a camada para **Somente lista** no admin. Para reverter o código, pause as edições e guarde uma segunda cópia. Na mesma sessão use git switch --detach "$(cat "$copia/revisao")", reinstale as dependências daquela revisão, colete os estáticos e faça Reload. A migração 0005 cria campos e tabelas. Uma versão anterior pode não preencher campos novos obrigatórios ao cadastrar registros. Antes de reabrir para escrita restaure a base compatível em ambiente separado, conciliando dados posteriores. Não reverta migrations destrutivamente sobre o banco em uso. Retorne com git switch main e repita a implantação.

## Implementação

| Componente | Função |
| --- | --- |
| portal/geo.py, portal/models.py, portal/migrations/0005_mapa.py | Coordenadas por imóvel ou condomínio, aprovação vinculada aos dados de divulgação, limites, centro, referências e Haversine |
| portal/catalogo.py, portal/mapa.py | Mesmo serviço de oferta vigente, faixa de preço, despesas, preferências e coleções do catálogo. Consulta leve dispensa fotos da galeria |
| portal/admin_geo.py, portal/admin.py | Confirmação, edição numérica, filtros e retirada em lote |
| templates/mapa e static/geo | Interface responsiva, editor, base, grupos, controles e cálculo pessoal |
| static/site.js | Atualiza os novos cards com a galeria e o estado de favoritos originais |

GET /api/mapa/pontos/ aceita os filtros comerciais, colecao e opcionalmente area=sul,oeste,norte,leste, zoom ou referencia com raio em metros. A caixa admite até 15 graus de latitude por 25 de longitude. O cursor é um deslocamento de até 400 itens por página. total_catalogo conta imóveis distintos após filtros comerciais, total_mapeavel conta os aprovados e total_na_area inclui o recorte solicitado. As ofertas são um dicionário de centavos por modalidade. GET /api/mapa/referencias/?q= retorna até oito referências aprovadas. POST /api/mapa/cards/ usa CSRF e uma lista JSON de até 24 códigos. Revalida publicação e posição e preserva a ordem. A camada administrativa da carteira exige superusuário.

O navegador carrega o conjunto comercial leve uma vez por alteração de filtros. Pan e raio usam esse conjunto em memória. Não há consulta por pixel, IP ou geocodificação. O limite do raio é inclusivo e aplicado antes da formatação. O modo regional é excluído de todo raio. A busca manual e o GPS são locais e não entram na URL. Abrir outra página exige novo gesto. Compartilhamento público preserva área ou referência. A disponibilidade é verificada a cada pedido, sem atualização em tempo real de abas ociosas. O cursor não é um instantâneo transacional. Se houver alterações durante uma carga, atualize a página. A escala prevista é regional, pois o serviço da V1 ainda avalia o catálogo em memória.

## Infraestrutura

[Leaflet 1.9.4](https://leafletjs.com/download.html) e [Leaflet.markercluster 2.0.0](https://github.com/Leaflet/Leaflet.markercluster) são distribuídos em static/vendor com as respectivas licenças. Usa-se a versão global do plugin e estilo próprio para os agrupamentos. As imagens da base são solicitadas pelo navegador diretamente ao OpenStreetMap. A origem do site e a região dos blocos podem ser inferidas, assim como a região de interesse pelos códigos de cards. Veja [política de tiles](https://operations.osmfoundation.org/policies/tiles/) e [licença e atribuição](https://www.openstreetmap.org/copyright). Mantenha o crédito, as políticas de cache e o Referer. Não faça pré-carga, download em massa, proxy ou uso offline da camada pública.

Não há chave comercial nem API paga. A hospedagem, banda e manutenção têm custos próprios. A camada comunitária tem capacidade limitada e pode ser bloqueada. Para trocar a base, adicione uma escolha permitida em Mapa.camada, gere a migração e implemente em static/geo/base.js a URL fixa, crédito, cache e zoom autorizados pelo fornecedor. Nunca aceite HTML ou URL de tiles arbitrários do painel. Não há necessidade de PostGIS, servidor Node ou processo permanente.

