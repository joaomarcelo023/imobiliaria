# Serra Viva • Portal imobiliário

Demonstração em português para Teresópolis, RJ. O nome, os anúncios e as imagens são fictícios. A marca não representa uma empresa cadastrada.

## Abrir no Windows

Nesta pasta, abra Iniciar.cmd e visite http://127.0.0.1:8000/. Mantenha a janela aberta. Ctrl+C encerra o servidor. O atalho procura o ambiente do projeto. Em outro computador, é preciso ter o Python 3.12 com o inicializador py e internet na instalação das bibliotecas. As imagens e fontes estão incluídas.

Instalação manual em PowerShell na pasta que contém manage.py

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py dicionario
.\.venv\Scripts\python.exe manage.py mapa_demo
.\.venv\Scripts\python.exe manage.py verificar
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Acesse /admin/ com a conta criada. Na instalação local original, pode usar ..\..\work\env\Scripts\python.exe no lugar de .\.venv\Scripts\python.exe. A chave local muda ao reiniciar se SECRET_KEY não estiver definida. Para manter a sessão entre reinícios, copie .env.example para .env e atribua uma chave aleatória longa.

## Roteiro de avaliação

1. Na home, abra o primeiro story. Em #0001, alterne compra e aluguel e confira os encargos. Abra a grade, as fotos e o condomínio.
2. Favorite o imóvel e entre em /minha-lista/. Os dados ficam somente neste navegador.
3. Em Filtros, escolha compra, apartamento, Agriões, dois quartos e preço máximo de 685000. O limite inclui #0001.
4. O cabeçalho, o painel da home e a listagem aceitam [pesquisa por texto e voz](docs/PESQUISA.md). O [mapa interativo](docs/MAPA_V1.md) usa localizações públicas aprovadas. A prévia de similares continua ilustrativa.
5. Os links de WhatsApp são desativados na demonstração. A coleção Em Alta depende de crescimento real. O ranking usa hoje e os seis dias locais anteriores.

## Operação

Acesse /painel/ com seu superusuário para editar a aparência e administrar as ofertas. Veja o [guia do painel e atualização por Git](docs/PAINEL.md).

- [Administração](docs/ADMINISTRACAO.md)
- [Publicação](docs/PYTHONANYWHERE.md)
- [Resultados e limites](docs/VALIDACAO.md)
- [Capturas do Chrome](docs/capturas/)
- [Inventário de imagens](seed_assets/manifesto.json)

O backend usa Django 5.2 LTS, templates, JavaScript nativo, SQLite em desenvolvimento e configuração opcional para PostgreSQL. O catálogo desta V1 carrega as ofertas públicas em memória por requisição, com consultas agrupadas. A paginação limita o HTML a 24 imóveis. Reavalie a filtragem em SQL antes de escalar para um catálogo grande.

## Ativos

Fotografias de demonstração geradas com ImageGen em grupos de ambientes, sem material fotográfico da referência. Cada código usa imagens do mesmo conjunto. Marca e mapa locais originais. Fontes Barlow e Barlow Condensed distribuídas sob SIL OFL em static/OFL.txt. Para remover anúncios fictícios, utilize a instalação limpa descrita no manual. Não copie a base da demonstração sobre dados reais.
