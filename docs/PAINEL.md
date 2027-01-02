# Painel visual

Acesse /painel/ com o usuário criado por createsuperuser. O painel usa a sessão do Django e exige superusuário ativo com acesso de equipe. O endereço /admin/ continua disponível para permissões, usuários, tipos, características, páginas institucionais e outras opções avançadas. Na tela inicial do admin há também um atalho para o painel visual.

## Primeira publicação em nivea.pythonanywhere.com

As alterações estão na pasta do repositório local. Para enviá-las ao GitHub, abra o PowerShell do Windows e confira os arquivos antes do commit.

```powershell
cd "C:\Users\panel\Documents\Codex\2027-01-01\fa-a-agora\outputs\Serra"
git status --short
git add config/urls.py portal/middleware.py portal/models.py portal/migrations/0002_configuracao_cantos_configuracao_paleta.py portal/painel.py portal/templatetags/painel.py portal/test_painel.py static/painel.css static/painel.js static/tema.css templates/admin/index.html templates/site.html templates/painel docs/PAINEL.md docs/capturas/painel-*.jpg README.md
git diff --cached --stat
git commit -m "Adiciona painel visual, editor de identidade e cadastro de imóveis"
git push origin main
```

No Bash do PythonAnywhere, antes de atualizar, confira o banco e o estado do Git.

```bash
cd ~/Serra
source ~/.venvs/serra/bin/activate
git status --short
python manage.py shell -c "from django.conf import settings; print(settings.DATABASES['default']['ENGINE'], settings.MEDIA_ROOT)"
```

Se houver alterações locais no servidor, revise e guarde uma cópia antes de prosseguir. Pause cadastros até o fim da atualização. Se o resultado for django.db.backends.sqlite3 com mídia em /home/nivea/Serra/media, confira a cota de disco e faça um backup fora da pasta pública.

```bash
umask 077
destino=$(mktemp -d "$HOME/backup-serra-XXXXXXXX")
echo "$destino"
python - "$destino" <<'PY'
from pathlib import Path
import sqlite3, sys
origem = sqlite3.connect("file:db.sqlite3?mode=ro", uri=True)
copia = sqlite3.connect(Path(sys.argv[1]) / "db.sqlite3")
origem.backup(copia)
assert copia.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
copia.close()
origem.close()
PY
tar -czf "$destino/media.tar.gz" media
git rev-parse HEAD > "$destino/versao.txt"
```

Para PostgreSQL use pg_dump conforme [o guia de publicação](PYTHONANYWHERE.md). Não prossiga se o backup falhar. Mantenha uma cópia protegida fora do servidor.

Com o backup pronto, execute no mesmo Bash

```bash
cd ~/Serra
source ~/.venvs/serra/bin/activate
git pull --ff-only origin main &&
python manage.py migrate &&
python manage.py collectstatic --noinput &&
python manage.py check
```

A migração 0002 acrescenta cor e formato dos cantos à configuração existente. Não há necessidade de recriar o banco, executar seed_demo, alterar o .env ou substituir o WSGI. Se os comandos terminarem sem erros, clique em Web → Reload. Abra https://nivea.pythonanywhere.com/painel/ e confira o catálogo antes de editar. Se faltar CSS, confira /static/ → /home/nivea/Serra/public e faça uma atualização completa no navegador.

## Operação

- **Visão geral** mostra os totais do catálogo público e os rascunhos. O mesmo imóvel pode aparecer em venda e locação. Clique no indicador para filtrar.
- **Aparência** permite trocar as marcas do topo e rodapé, o ícone, a paleta, os cantos dos cartões, imagens, textos de abertura e captação. A prévia é uma simulação local de parte da home. O nome da marca não modifica letras embutidas nas imagens. Escolha arquivos novos nos campos de logo. Salve e use Ver site para conferir o resultado completo.
- **Atendimento** concentra contatos, horários, privacidade e mensagens de WhatsApp. Na demonstração local, o envio de visitantes ao WhatsApp continua desativado.
- **Bairros** e **Condomínios** permitem preparar a localização. Ao cadastrar um imóvel é possível abri-los em outra aba e depois usar Atualizar opções.
- **Imóveis → Novo imóvel** sugere um código único. Confira antes de salvar, pois o código ficará fixo. Use a situação Rascunho enquanto o imóvel estiver incompleto. O campo Número e complemento privados fica fora da ficha pública. Evite informações pessoais nas legendas, textos e imagens.
- Em **Valores**, marque Venda, Locação ou ambas. Digite valores como 685.000,00. Em cada despesa informe se é à parte, incluída, isenta ou desconhecida. Para suspender uma modalidade, altere sua situação. Para retirar a última, suspenda também o imóvel.
- Em **Fotos**, escolha a capa e use Adicionar fotos para a galeria. Arraste ou use as setas. Expanda Legenda, visibilidade e enquadramento para as opções individuais. O limite do aplicativo é 12 MB por imagem. A hospedagem pode limitar o tamanho total por envio. Para lotes grandes, salve em etapas.
- Em **Divulgação**, ajuste os destaques, a participação nas seleções e o texto dos buscadores. Clique em Publicar para validar a ficha. Ao editar, confira a situação antes de salvar. Use Ver ficha salva para conferir a última versão registrada com capa.
- **Stories** controla imagem, posição, modalidade e período. **Coleções** mantém as sete regras existentes. Selecione a capa e as exceções manuais em cada uma.

## Verificação local

No ambiente virtual de desenvolvimento com Chrome e Playwright instalados, execute no PowerShell

```powershell
$env:TESTAR_PAINEL="1"
python manage.py test
```

O teste de navegador usa banco e mídia temporários. Gera capturas da demonstração em docs/capturas. Sem a variável TESTAR_PAINEL, o teste do Chrome é pulado. Não há senhas padrão.

## Ativar e ocultar imóveis de demonstração

Para atualizar uma instalação existente do painel, envie as alterações do repositório pelo Git, faça o backup do banco e da mídia e siga os comandos de atualização indicados acima. A migração 0003 mantém o modo de demonstração desligado por padrão no servidor. Preserve o .env atual e o banco de produção.

1. Entre em /painel/visual/ com a conta de superusuário. Salve outras alterações pendentes antes de usar o botão.
2. Em Imóveis de demonstração, clique em Ativar imóveis demo. A confirmação informa que os exemplos ficam públicos. Aguarde a mensagem de conclusão. Na primeira vez, o banco recebe 16 imóveis, três condomínios, bairros de exemplo e stories. As fotos são importadas de seed_assets para a mídia do servidor. Confira a cota do plano antes desta primeira carga.
3. Confira as fichas identificadas como Demo. No servidor, esses anúncios não geram conversas nem visitas comerciais. Os indicadores do painel visual e a contagem de captação continuam considerando apenas os imóveis reais.
4. Clique em Ocultar imóveis demo para retirar os exemplos da navegação pública, incluindo links diretos, filtros e listas. A preferência fica gravada no banco. Os exemplos e arquivos permanecem armazenados para a próxima ativação.

Enquanto houver exemplos na página inicial, no catálogo ou em uma listagem, essa página recebe noindex. As fichas reais mantêm suas regras de indexação e contato. Antes de divulgar comercialmente o site, oculte os exemplos e confira o sitemap. O admin avançado continua permitindo acesso aos registros armazenados. Evite editar os registros DEMO como se fossem anúncios comerciais.
