# Pesquisa por texto e voz

A lupa do cabeçalho e a da página inicial começam uma pesquisa. Na listagem, **Refinar esta busca** reaproveita os critérios e a coleção. Digite “comprar casa no Alto até 1 milhão”, refine com “só as com piscina” e depois “tirar o filtro de piscina”. As opções da home também funcionam diretamente. Compartilhe o endereço da listagem. As fichas, o mapa interativo, os similares e a marca configurada continuam independentes da pesquisa.

## Administração

Entre como superusuário em /painel/pesquisa/ ou clique em **Simular pesquisa**. O diagnóstico mostra intenção, tokens normalizados, intervalos no original, regras, pendências, critérios e contagem. O simulador não grava estatísticas. A prévia por código usa a rota administrativa. A listagem abre o catálogo normal, onde navegar para uma ficha pública volta a ser uma visita.

No **Admin avançado**, em **Pesquisa • sinônimos e conceitos**, cadastre um termo literal e somente um destino. Para aprovar uma grafia alternativa, use peso zero, marque ativo e teste novamente. Para um conceito como “boa para receber amigos”, crie várias linhas com o mesmo termo, uma por característica, com pesos de 1 a 100. Pesos só ordenam. Nome oficial tem precedência, depois a prioridade do sinônimo. Empates entre destinos pedem escolha. Um item sem oferta visível não entra no léxico de endereços. O servidor reconstrói o léxico em cada pedido, sem cache persistente entre workers. A consulta de sugestões usa projeções públicas, até 60 códigos por prefixo e devolve até oito opções. Não carrega fotos.

Em **Pesquisa • voz e preços**, ajuste a tolerância inicial de 10%, a duração de 5 a 60 segundos (padrão 30) e um dos três modos. **Desativada** remove microfones nas próximas páginas carregadas e mantém a digitação. **Somente local** exige confirmação de disponibilidade no dispositivo. O modo flexível oferece a opção do navegador após aviso. Para desligar o processamento externo, selecione somente local e salve. Recarregue páginas abertas.

Em cada imóvel ou condomínio, marque **Ausências confirmadas** apenas após verificar a informação. Sem evidência, “sem piscina” fica em **A confirmar**, fora do total. O escopo inicial é privativo. A restrição coletiva adicional exige ausência confirmada tanto de piscina fria quanto aquecida. O comando dicionario inclui termos iniciais e cria características faltantes como térrea, aceita pet e condomínio fechado. Não classifica nenhum imóvel. Desative um termo inicial para conservar a decisão ao repetir o comando.

## Contrato e limites

O Django recebe POST com CSRF em /pesquisa/interpretar/ (texto, canal opcional, contexto assinado e eventual escolha). Até 500 caracteres e 100 tokens. Responde com HTML de revisão ou redireciona a uma URL interna. POST /pesquisa/sugestoes/ recebe q de 2 a 80 caracteres. A interface espera 250 ms, cancela a consulta anterior e descarta respostas antigas. GET /imoveis/, /selecao/<slug>/ e /api/imoveis/contagem/ passam por portal.catalogo.buscar. A listagem pagina 24 itens. A contagem e o POST de interpretação não precisam renderizar cartões.

| Cadastro V1 | Critérios públicos |
| --- | --- |
| Imovel.situacao, capa, slug, bairro, tipo ativo e ExibicaoDemo | Apenas publicados visíveis com Oferta.ativa, preço positivo e vigência atual |
| Oferta.modalidade e preco | negociacao=venda ou aluguel e preco_min, preco_max na mesma oferta |
| Oferta.despesas, mensal, incompleto | aluguel puro, base=condominio ou mensal=on. Valores incluídos não são somados. Encargos necessários desconhecidos ficam pendentes |
| Bairro, Condominio, Imovel.mostrar | bairro, cidade, predio, via por slug. Somente mostrar=rua entra nas sugestões de ruas. rua e condominio manuais preservam a busca parcial anterior |
| Imovel.area e campos de origem | area de referência, privativa, construida, terreno explícitos |
| quartos, suites, vagas, banheiros, andar | Os três primeiros sem sufixo usam a seleção manual com 4 significando 4+. banheiros manual é mínimo. quartos_eq=4 exige exatamente quatro |
| atributos, ausentes | atributo repetido exige todos. ou=piscina%7Cchurrasqueira aceita um dos dois. sem_atributo exige ausência comprovada. preferir=lareira%3A1 dá peso positivo, peso negativo penaliza |
| Tipo e locais | tipo e bairro repetidos aceitam alternativas. sem_tipo, sem_bairro, sem_predio, sem_via e sem_cidade excluem |

Os números aceitam sufixos _eq, _min, _max, _gt e _lt. Os dois últimos são estritos. Valores monetários usam Decimal, com centavos. “Até 500” significa 500 reais. “Entre 500 e 800 mil” herda a escala dentro da faixa. “Comprar casa de 1 milhão” usa preco_alvo e limites visíveis. Remover a negociação retira o orçamento dependente. A ordenação manual prevalece sobre preferências. A consulta inicial nunca expande o teto. Sem resultados, até cinco consultas adicionais independentes geram no máximo três alternativas com ganho, inclusive aumento opcional de 10% quando aplicável.

Resultado v1 em portal/pesquisa/interpretador.py contém modo, filtros com listas de valores, intenção, tokens, trechos, pendências e opções. Estados pronto, esclarecer, parcial, sem_interpretacao e codigo_nao_encontrado. Intenções buscar, abrir_codigo, proprietario_alugar e proprietario_vender. “Casa até 800 mil” pergunta a negociação. “Quero alugar meu imóvel” abre o contato de proprietário. “Apartamento perto do Alto” informa a impossibilidade de calcular proximidade. #001548 mantém os zeros. O mesmo código precisa continuar público ao abrir a ficha.

A gramática é determinística e limitada. Não resolve qualquer frase em português, distância, grupos lógicos arbitrários ou atributos não cadastrados. Sugestões aproximadas exigem confirmação, inclusive as de pontuação elevada. A comparação aproximada considera tokens de pelo menos cinco letras e até 350 termos na interpretação ou 200 nas sugestões. O refinamento usa os filtros da URL assinados no formulário. “Nova busca” descarta esse estado. A V1 ainda carrega o catálogo publicado em memória para listar e contar, com consultas relacionadas em lote. Reavalie com catálogos maiores.

## Privacidade

Não há pacote de IA, token externo, gravação nem upload de áudio pela aplicação. Somente após um gesto o navegador verifica pt-BR e pode oferecer instalação. O modo externo exige consentimento por tentativa e pode enviar áudio ao fornecedor do navegador. O ditado só sai da interface como texto confirmado. Sugestões usam o trecho digitado. O ditado do teclado do celular é um recurso independente do sistema. A consulta do catálogo requer conexão mesmo com reconhecimento local. Consulte [SpeechRecognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition), [disponibilidade](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/available_static) e [instalação](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/install_static).

A aplicação não persiste frases. As estatísticas agregam dia, canal informado, estado, modalidade canônica, faixa de resultados e número de pendências. Excluem equipe e simulação. Sem perfil por IP. A limitação por minuto usa um resumo temporário do segredo CSRF em cache por processo (35 interpretações e 100 sugestões). Não substitui controle no proxy. O histórico e logs de acesso podem conter os filtros estruturados. Mantenha DEBUG desligado, evite registro de corpos POST e revise retenção de logs do provedor. A aplicação não controla registros de terceiros.

## Verificação local

Use Python 3.12 em ambiente virtual com requirements.txt. Para os testes opcionais de interface, instale Playwright no ambiente de desenvolvimento com python -m pip install playwright e tenha Google Chrome disponível. A suíte usa banco de teste e mídia temporária. Os dados fictícios incluem Alto, Agriões, Comary, Golden Green, 001548, múltiplas ofertas, encargos desconhecidos e imóvel suspenso. Não importe esses exemplos em produção.

~~~powershell
python manage.py check
python manage.py makemigrations --check --dry-run
$env:TESTAR_PAINEL="1"
$env:CAPTURAR="1"
python manage.py test
python manage.py medir_busca
~~~

Medição em Windows, Python 3.12.14, Django 5.2.20 e SQLite com 16 imóveis fictícios. Foram 40 repetições após aquecimento por operação, sem tempo de rede, HTML ou escrita de métricas. SQL medido em uma execução separada. Não representa desempenho no servidor.

| Operação | Mediana em ms | p95 em ms | SQL |
| --- | ---: | ---: | ---: |
| Interpretador com léxico pronto | 0,28 | 0,32 | 0 |
| Sugestões para ap com léxico novo | 8,10 | 12,26 | 9 |
| Consulta com catálogo | 13,56 | 22,08 | 12 |
| Contagem e facetas com catálogo | 13,87 | 21,77 | 12 |

| Plataforma | Evidência |
| --- | --- |
| Chrome 159.0.8154.113 em Windows | Chrome real automatizado, com e sem JS, toque emulado, larguras de 360, 390, 768, 1024, 1350 e 1440 px. API de fala simulada, sem microfone físico |
| Chrome Android | Sem dispositivo físico testado |
| Safari iPhone | Sem dispositivo físico testado |

No iPhone, abra o endereço HTTPS da própria página no Safari. Digite “casa no Alto” e guarde os resultados. Toque no microfone, confira o aviso e cancele. Verifique o texto anterior. Repita, autorize somente o modo desejado e dite a mesma frase. Pare, edite e confirme uma vez. Compare filtros e resultados. Teste também negar permissão, mudar de aba, usar o teclado e desligar a voz pelo admin. Em somente local, se pt-BR não for confirmado, a alternativa deve ser digitar. Repita no Android e desktop, registrando aparelho, sistema, versão e comportamento. Veja [sugestões](capturas/pesquisa-sugestoes.jpg), [revisão](capturas/pesquisa-revisao.jpg) e [simulador](capturas/pesquisa-simulador.jpg).

## Git e PythonAnywhere

No computador, na pasta Serra, confira os arquivos antes de enviar. Inclua a migração 0003 do controle de demonstração se ainda estiver pendente. Não envie .env, banco, public ou media.

~~~powershell
git status --short
git add README.md config portal templates static docs
git diff --cached --stat
git commit -m "Adiciona pesquisa por texto e voz e controle dos imóveis demo"
git push origin main
~~~

No Bash do PythonAnywhere, confirme que git status está limpo. Em uma janela de manutenção, faça backup antes de migrar. Para SQLite, use o bloco abaixo. Se usar PostgreSQL, substitua a linha de backup SQLite por um backup do banco contratado e valide a restauração. Mantenha a cópia privada fora das pastas públicas.

~~~bash
cd ~/Serra
source ~/.venvs/serra/bin/activate
git status --short
umask 077
copia="$HOME/backup-serra-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$copia"
git rev-parse HEAD > "$copia/revisao"
cp .env "$copia/"
if [ -d media ]; then cp -a media "$copia/"; fi
if [ -f db.sqlite3 ]; then python -c 'import sqlite3,sys; sqlite3.connect("db.sqlite3").backup(sqlite3.connect(sys.argv[1]))' "$copia/db.sqlite3"; fi
~~~

Depois do backup confirmado, execute na mesma sessão. Não altere HOST, SECRET_KEY nem o modo DEMO.

~~~bash
git pull --ff-only origin main &&
python -m pip install -r requirements.txt &&
python manage.py migrate &&
python manage.py dicionario &&
python manage.py collectstatic --noinput &&
python manage.py check &&
python manage.py check --deploy
~~~

Em **Web → nivea.pythonanywhere.com → Reload**, recarregue o aplicativo. Verifique /, /imoveis/ e /painel/pesquisa/. Se ocorrer erro, confira **Web → Error log** sem divulgar segredos. O alerta W004 é sobre HSTS. Só habilite essa política após validar HTTPS em toda a instalação.

Para reverter o código, suspenda alterações durante a manutenção, guarde também uma cópia da situação atual e use git switch --detach "$(cat "$copia/revisao")" na mesma sessão. Reinstale as dependências da revisão, execute collectstatic e faça Reload. As migrações novas são aditivas. Não remova tabelas nem restaure um banco antigo sobre cadastros recentes. Se precisar recuperar dados, restaure o backup primeiro em base separada e confira diferenças antes de trocar. Para retornar à versão atual use git switch main e repita a atualização.

