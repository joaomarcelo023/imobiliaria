# Como colocar um imóvel no mapa

Entre no **Painel → Mapa da carteira**. A tabela separa publicação do anúncio, precisão cadastrada e presença no mapa público. Abra o cadastro pelo código. Outra opção é abrir a edição do imóvel no painel e usar **Localização geográfica**. Salve antes qualquer outra alteração. No Django Admin, os cadastros de imóveis e condomínios têm a mesma seção.

## Casa com endereço protegido

1. Confira cidade e bairro. Em localização e privacidade, escolha a divulgação pública permitida. Revise também título, fotos e descrição para evitar expor número, fachada identificável ou detalhes internos.
2. Escolha **Aproximada** e **Própria**. A posição real é opcional e restrita ao cadastro. Use latitude e longitude em campos separados, nessa ordem. A vírgula é aceita como separador decimal. Coordenadas do Sudeste brasileiro normalmente têm os dois sinais negativos.
3. Para editar visualmente, clique em **Abrir mapa para posicionar**. A base abre no centro regional. O fornecedor da imagem pode identificar a região explorada. Preencher os números dispensa abrir o mapa.
4. Use **Marcar posição real** para o quadrado azul privado. Use **Definir posição pública** para o círculo verde. Clique no local desejado ou arraste o ponto ativo. Com foco no mapa, use Alt e as setas para ajuste fino. **Desfazer** volta uma edição. **Cancelar** restaura os valores de quando o editor foi aberto.
5. Escolha uma referência pública plausível, por exemplo uma esquina próxima. Evite apontar outra residência. O círculo de 100 a 300 m é uma orientação. Com posição real preenchida, o cadastro aproximado exige distância entre 30 m e 2 km. O sistema também sinaliza pares incompletos ou a mais de 100 km do centro configurado.
6. Marque **Exibir no mapa** e a autorização de divulgação. Salve. **Ver como visitante** no editor de imóveis mostra a posição pública já salva e disponível. A prévia retira o marcador privado da camada. Confira a ficha pública e o mapa pelo site.

É necessário que o anúncio esteja publicado com capa, tipo ativo e pelo menos uma oferta disponível, vigente e de preço positivo. Mudar o ponto público, política de endereço ou vínculo relevante exige nova revisão. Uma alteração feita fora do editor pode cancelar a aprovação. Não compartilhe capturas do admin com dados reais.

## Empreendimentos, herança e bairros

- **Exata** exige autorização para divulgar o endereço completo e o respectivo texto público. Preencha o par público explicitamente. O sistema não copia os campos privados.
- **Herdar do condomínio** exige que o condomínio esteja publicado com posição própria aprovada. Vincule a unidade ao condomínio do mesmo bairro, selecione a mesma precisão e confirme a unidade. Para posição exata, autorize os dois endereços. As unidades ficam juntas. Remover ou ocultar o ponto de origem retira as posições herdadas na próxima consulta.
- **Regional** usa uma referência ativa da categoria bairro, vinculada ao mesmo bairro do imóvel. Escolha **Centro do bairro** e a referência correspondente. A posição representa a região. Não participa de listas por distância.
- **Oculta** exige desmarcar a exibição. Para retirar vários anúncios, selecione-os em **Imóveis** e aplique **Retirar do mapa e cancelar aprovação**. Eles continuam no catálogo conforme sua situação comercial. Para revisar, use os filtros de localização à direita e confira a carteira. Um anúncio sem ponto pode estar publicado normalmente.

## Cadastrar um lugar

No **Mapa da carteira → Referências**, adicione nome, slug único, categoria, bairro e fonte verificada. Use nomes alternativos separados por vírgula, por exemplo uma abreviação conhecida do lugar. Confira data de revisão e prioridade. Selecione somente uma localização de uso público. Marque a confirmação e salve. Desative a referência se a posição perder validade. Uma referência de rua é um ponto representativo. O sistema não procura endereços em serviços externos.

## Ajustar a experiência

Abra **Mapa da carteira → Configuração do mapa**. Crie a configuração se estiver vazia. O padrão é o centro de Teresópolis, zoom 13, com raio de 1 km. Use a lista de raios em metros, incluindo o raio padrão. Para suspender a base, selecione **Somente lista** e salve. Recarregue as páginas abertas. A imagem ilustrativa de reserva fica em **Admin avançado → Configuração do portal → Mapa**. Ela nunca representa uma posição calculada.

| Sintoma | O que conferir |
| --- | --- |
| Mapa cinza | Internet, bloqueio do provedor, camada e Referer. Use a lista durante indisponibilidade |
| Ícones ausentes | collectstatic, /static/, pasta vendor e Reload |
| Posição errada | Sinais, ordem latitude e longitude, bairro, herança, precisão e aprovação |
| Painel cobrindo o mapa | Recolha a lista, saia de Só a lista e confira a orientação. O crédito deve ficar visível com o mapa |
| Totais diferentes | Filtros, coleção, área aplicada, raio, imóveis regionais, pendências, vigência das ofertas e exibição de demos |
| Localização negada | Use HTTPS, revise a permissão no navegador ou selecione um lugar. O site não pede a posição automaticamente |

