# Evidências e limites da V1

## Lista de verificação local

- [x] Diretório inicial sem projeto ou Git. Ambiente Windows, Python 3.12.14, Django 5.2.20, SQLite e Chrome instalado.
- [x] ZIP extraído em pasta temporária. Migrações em bancos novos, duas cargas e verificação do manifesto. 16 imóveis, 3 condomínios e 16 stories. Foram usadas as dependências já instaladas no virtualenv.
- [x] check sem erro, makemigrations --check --dry-run sem mudança. collectstatic em configuração de produção com 139 arquivos processados.
- [x] check --deploy com um aviso security.W004. HSTS fica em zero até validar o HTTPS do domínio. Configuração local de produção com WSGI importado, banco SQLite vazio inicializado por --base e noindex. Respostas 200 para home, catálogo, login, robots e sitemap e 404 para caminho inexistente.
- [x] 16 testes Django aprovados. 13 consultas ao carregar /imoveis/ tanto com 1 quanto com 16 imóveis. Inspeção de 73 destinos de links e arquivos. O custo de memória e processamento cresce com o catálogo.
- [x] Fluxo Playwright aprovado, inclusive verificação de erros do console na aba principal. Capturas em docs/capturas. A janela foi redimensionada para 360, 390, 768, 1024, 1350 e 1440 px. Sem transbordamento horizontal da página nos testes de home e catálogo.
- [ ] Validação externa de PostgreSQL, domínio, HTTPS, painel PythonAnywhere, restauração de backup e Search Console. Dependem de infraestrutura real. Execute o roteiro de publicação num ambiente de homologação antes de receber visitantes.

## Reproduzir

Execute na raiz, com o ambiente ativado e sem variáveis de produção ou banco externo. O teste de navegador usa um diretório temporário, a porta 8174 e Chrome instalado. As credenciais efêmeras de teste não são distribuídas.

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py seed_demo
python manage.py seed_demo
python manage.py verificar
python manage.py test
python manage.py collectstatic --noinput
python -m pip install playwright==1.66.1
python navegador.py
```

## Cobertura dos cenários solicitados

| IDs | Verificado | Alcance e revisão adicional |
|---|---|---|
| 01–03 | Idempotência, edição preservada, quatro áreas visuais e filtro separado | Estrutura HTML e fluxo no Chrome. Sem auditoria de todas as permissões do navegador |
| 04 | Arraste, seta, toque para abrir e destino da partilha com Web Share simulado | Testar cancelamento e clipboard em dispositivos reais para confirmar permissões |
| 05–07 | Criação vinculada no painel, rejeição sem capa, preço inválido, ofertas simultâneas e retirada parcial | Envio múltiplo de duas fotos e gravação no admin |
| 08–09 | Compra separada, R$ 474,50, R$ 2.474,50, R$ 2.186,22, desconhecidos e arredondamento anual | Cálculo Decimal |
| 10–12 | Contagem e resultado para Agriões, dois quartos, R$ 685.000, terreno, 4+, zero e atributos | Edição rápida testada. Não se forçou inversão das respostas de rede. Verificar com atraso artificial na primeira requisição para detectar contagem obsoleta |
| 13 | Grade, próxima foto pelo teclado, legenda, Escape, aba de condomínio e toque simulado | Sem par fotográfico ambientado no inventário. Para validar o divisor, cadastre duas imagens do mesmo ângulo em uma foto |
| 14–15 | Favorito removido em segunda aba, histórico A/B/A e limpeza | Confirmar persistência após reiniciar navegador e bloqueio de armazenamento em perfis distintos |
| 16–17 | Deduplicação por dia, mudança de modalidade, janela anterior, sete seleções e exclusão de item | Não houve teste de carga simultânea. Repetir com sessões paralelas no PostgreSQL |
| 18 | Construção e decodificação de mensagens com número sintético no teste | Nenhum contato real, envio ou abertura externa |
| 19 | Alteração de marca, ícone, banner, mapa e capa pelo modelo, preservação de story próprio, fallback por erro simulado e upload no admin | Repetir cada troca pelo painel após Reload para conferir cache e persistência no destino |
| 20–22 | Suspensão, arquivamento, privacidade, URLs antigas, sitemap, JSON-LD analisado, HTML sem executar JS, upload rejeitado e autenticação | Sem validador externo de resultados enriquecidos |
| 23–25 | Teclado, toque emulado, múltiplas larguras, 301 e instalação limpa | Falta auditoria com leitor de tela, contraste completo, zoom alto, redução de movimento e aparelhos físicos. Conferir principalmente diálogos e galerias |

## Comparação visual

A referência foi aberta no Chrome, incluindo a listagem, menu, filtro e uma ficha com aba de condomínio. Na home de 1350 px, H1 em x=20, y=142 e primeiro story com 157 × 251 px. Em 390 px o H1 da referência apareceu em y=236. Na implementação a faixa tem oito itens próximos de 153 × 245 px em 1350 px. O topo é mais compacto. Foram revistos o posicionamento das setas e o aviso de indisponibilidade em telas pequenas. Não foram salvas imagens de terceiros. A expansão de todas as opções da referência não foi confirmada.

## Limitações específicas

- Fotos sintéticas com 356 a 412 px de largura por recorte. Zoom exibe menos detalhe que originais em alta resolução. O mapa e o cartão de compartilhamento são artes locais. Variantes maiores dependem da resolução enviada. Não há remoção automática de arquivos antigos.
- As buscas ilustrativas, o mapa e os similares são propositadamente inertes. No catálogo a comparação exige modalidade e todos os filtros usam uma coleção em memória por requisição. Algumas contagens de atributos são calculadas dentro do resultado corrente. O autocomplete usa a lista nativa do navegador. A cidade inicial é única.
- A interface administrativa cobre os cadastros e imagens. Alguns títulos fixos, a estrutura do menu e os ícones de interface continuam no código. O domínio e a indexação ficam no ambiente. Campos monetários aceitam formato localizado sem máscara automática. Os encargos adicionais são agrupados em Outros. O ranking do painel é de sete dias, com consulta de visitas por data. A prévia é voltada a fichas com capa cadastrada.
- A URL antiga do imóvel é resolvida pelo código. Mudanças de slug de condomínio ou página institucional não mantêm histórico. O sitemap cobre rotas principais e fichas. Alterações isoladas de variantes de mídia, imagens associadas e páginas editoriais não têm todas as opções de metadados ou sitemap de imagem.
- Não foram medidos LCP, INP e CLS de laboratório ou de campo. Medir depois da publicação com o volume e as fotos reais. Metas no percentil 75 de até 2,5 s, 200 ms e 0,1, respectivamente. Não há garantia de indexação, posicionamento nem tráfego.
