# Publicar no PythonAnywhere

## Preparar ambiente limpo

Envie o ZIP do projeto para a conta. Os comandos presumem que a extração criou ~/Serra. Evite enviar .env, *.sqlite3, media_demo, public e o virtualenv do Windows. Confirme Python 3.12 no painel Web e no Bash. É a versão testada localmente. A versão do virtualenv precisa ser igual à do aplicativo. Confira os [sistemas disponíveis](https://help.pythonanywhere.com/pages/SystemImage/).

```bash
cd ~/Serra
python3.12 -m venv ~/.venvs/serra
source ~/.venvs/serra/bin/activate
python -m pip install -r requirements.txt
umask 077
test -f .env || python -c 'import secrets; print("PRODUCAO=1\nDEMO=0\nINDEXAR=0\nHSTS=0\nSECRET_KEY="+secrets.token_urlsafe(64))' > .env
chmod 600 .env
nano .env
```

Defina HOST com o domínio preferencial sem protocolo, barra ou porta. O código deriva a origem HTTPS, a lista de hosts, a verificação CSRF e as URLs canônicas dessa variável. A chave privada fica fora do Git. Confirme o plano para domínio próprio e PostgreSQL. PostgreSQL é um adicional nos planos pagos. SQLite é a alternativa para avaliação local. Consulte os [bancos disponíveis](https://help.pythonanywhere.com/pages/KindsOfDatabases/) e a [configuração de domínio](https://help.pythonanywhere.com/pages/CustomDomains/).

Em produção defina PGHOST, PGPORT, PGDATABASE, PGUSER e PGPASSWORD no .env com os parâmetros fornecidos pelo banco. Exemplo sem credenciais reais

```ini
HOST=portal.example.org
PGHOST=db.example.org
PGPORT=5432
PGDATABASE=serra
PGUSER=usuario_da_aplicacao
PGSSLMODE=require
```

Preencha PGPASSWORD no editor. Confira o suporte TLS do provedor. Prefira verify-full com certificado raiz e nome de servidor verificados quando suportado. Sem PGHOST o projeto abre db.sqlite3. Não alterne bancos depois de cadastrar imóveis sem migrar os dados.

```bash
cd ~/Serra
source ~/.venvs/serra/bin/activate
python manage.py migrate
python manage.py seed_demo --base
python manage.py createsuperuser
python manage.py collectstatic --noinput
python manage.py check --deploy
python manage.py verificar
```

A opção --base importa marca, imagens globais, tipos, características e coleções, sem anúncios. Revise e substitua as artes antes de liberar o acesso. O comando sem essa opção exige modo de demonstração local, usa demo.sqlite3 e media_demo e não sobrescreve edições de registros existentes. Mantenha demonstrações fora do site público.

## Aplicativo Web

1. Em Web → Add a new web app, escolha o domínio, Manual configuration e a versão Python do ambiente. Configure o diretório de trabalho e código como /home/SEU_USUARIO/Serra e o virtualenv como /home/SEU_USUARIO/.venvs/serra. Substitua SEU_USUARIO pelo usuário da conta.
2. Copie docs/wsgi_pythonanywhere.py para o arquivo WSGI indicado pelo painel. A carga das variáveis precede o Django. O servidor é WSGI. O runserver fica restrito ao desenvolvimento. Consulte o [guia de implantação](https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/).
3. Em Static files associe /static/ a /home/SEU_USUARIO/Serra/public e /media/ a /home/SEU_USUARIO/Serra/media. Crie media com mkdir -p ~/Serra/media. Os uploads são persistentes. Evite substituir essa pasta ao atualizar. As variantes consomem espaço adicional, confira a cota após um lote. Veja o [guia de estáticos](https://help.pythonanywhere.com/pages/DjangoStaticFiles/).
4. Configure DNS e certificado do host preferencial. Redirecione o outro host, com ou sem www, para o preferencial via 301 no provedor de domínio, com HTTPS válido em ambos. Só confie no cabeçalho X-Forwarded-Proto se o proxy o substituir. Verifique isso antes de habilitar tráfego real. Use Reload. Confira com curl -IL nas duas versões e em HTTP. Corrija ciclos antes de ativar HSTS. Depois do teste de HTTPS defina HSTS=300 e reavalie antes de aumentar.
5. Proteja a homologação com controle de acesso. INDEXAR=0 solicita noindex e mantém o sitemap vazio. Isso não protege dados confidenciais. Preencha o WhatsApp e revise marca, CRECI, endereço, fotos e política antes de mudar INDEXAR para 1 e usar Reload.

## Conferência e diagnóstico

- Teste login, upload, reordenação, permanência das fotos após Reload, favicon, telas menores, formulários, mídia, filtros, canonical, links de contato sem envio, robots.txt, sitemap.xml, página ausente e prévia anônima.
- Confira em Web os logs Error, Server e Access. Em 400 valide HOST. Em 403 valide HTTPS, origem e cookies CSRF. Em 500 confira importação WSGI, ambiente, permissões, banco e migrações. Para CSS ausente reveja collectstatic e mapeamentos. Para foto quebrada confira /media/ e rode verificar.
- Valide a propriedade por DNS ou use o campo Verificacao para o conteúdo da metatag do Search Console. Inspecione uma ficha, confirme a canonical e envie /sitemap.xml. Acompanhe páginas indexadas e relatórios de experiência. A indexação e a exibição de resultados enriquecidos dependem do Google. Consulte [Google Search Essentials](https://developers.google.com/search/docs/essentials), [sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview) e [Schema.org](https://schema.org/RealEstateAgent).

## Manutenção e reversão

Programe uma tarefa diária com o comando abaixo. O ranking calcula a janela mesmo sem limpeza. A retenção descrita na política depende do agendamento.

```bash
cd ~/Serra && ~/.venvs/serra/bin/python manage.py limpar_visitas && ~/.venvs/serra/bin/python manage.py clearsessions
```

Antes de atualizar, pause gravações e guarde a versão do código, .env protegido, banco e mídia do mesmo instante. Use credenciais do banco por ambiente ou .pgpass protegido e cliente PostgreSQL compatível. Mantenha cópia criptografada fora da conta. Exemplo em Bash para PostgreSQL com variáveis PG* exportadas

```bash
cd ~/Serra
umask 077
destino=$(mktemp -d)
pg_dump -Fc -f "$destino/banco.dump" "$PGDATABASE"
tar czf "$destino/media.tar.gz" media
pg_restore --list "$destino/banco.dump"
tar tzf "$destino/media.tar.gz" | head
```

Para SQLite use a função backup do sqlite3 ou .backup com a base sem gravações. Ensaie a restauração em banco vazio separado com pg_restore --no-owner -d NOME_DA_BASE_DE_TESTE e o arquivo dump. Extraia a mídia numa cópia isolada do projeto, configure o ambiente dessa cópia, confira contagens, verificar, login e galerias. Para reverter, restaure o trio código, banco e mídia compatível, refaça o virtualenv e collectstatic e use Reload. Teste atualizações de segurança em ambiente separado e revise os pins antes de promover. Nunca apague arquivos órfãos sem verificar todos os vínculos.
