# Motor Profissão em Alta — desenho de implementação

## Objetivo

Adicionar ao Prof Greg um segundo motor de desenvolvimento de cursos, selecionado após a autenticação. Os cursos existentes pertencem à BuildStak; o novo motor produz conteúdo em português para o Profissão em Alta. A seleção do motor deve acompanhar cada curso e cada trabalho em fila, inclusive após reinícios, e não depender apenas da interface.

## Experiência

- Selecionar BuildStak ou Profissão em Alta após o acesso autenticado, com opção de trocar de ambiente.
- Oferecer administração, entrada do curso, gerenciamento de aulas, Lesson Fixes e gerador de vídeo em ambos os ambientes.
- No Profissão em Alta, apresentar os fluxos e mensagens em português e não oferecer marketing.
- Produzir uma apresentação por aula e uma apostila consolidada para todo o curso.
- Manter o comportamento do Lesson Fixes existente, respeitando o motor e os artefatos do curso selecionado.

## Limites identificados no código atual

O formulário em `tools/greg_ui_server.py` grava inglês e público de construção residencial dos EUA no intake. `tools/greg_live_production.py` contém instruções, verificações e formatos específicos da BuildStak em várias etapas, incluindo mapa, pesquisa, capítulos, revisão e apresentações. Os trabalhos existentes são identificados pelo slug e estágio; a separação de cursos e a atribuição de regras ao trabalhador precisam ser aplicadas também no servidor. A autenticação de acesso é externa à página servida por esse arquivo. Uma tradução isolada da interface ou um campo de idioma no intake não altera essas regras.

## Sequência necessária

1. Definir identificação persistente e imutável do motor por curso, com compatibilidade para cursos existentes e prevenção de colisões ou acesso ao curso de outro motor.
2. Propagar e validar essa identificação nos endpoints, filas, trabalhadores, artefatos e operações de revisão. Preservar o isolamento mesmo em chamadas diretas à API.
3. Criar o seletor e adaptar administração, intake e gerenciamento, incluindo tradução completa e remoção da seção de marketing apenas no novo motor.
4. Definir e implementar contratos de produção e verificação em português, independentes das premissas de construção dos EUA e das regras de idioma da BuildStak.
5. Implementar a geração e revisão da apostila consolidada do curso e a geração de uma apresentação para cada aula, com aprovações e rastreabilidade.
6. Integrar Lesson Fixes e Video Generator aos artefatos do novo motor, mantendo as regras e os dados existentes da BuildStak.
7. Exercitar os dois fluxos, inclusive retomada de trabalhos, isolamento entre motores, cursos antigos e falhas de geração, antes de disponibilizar a seleção como funcional.

## Requisitos definidos pela pessoa responsável

- Público prioritário: estudantes de ensino superior, técnico e profissionalizante; também alunos do ensino médio e profissionais. As instituições contratam e distribuem os cursos. Mercado brasileiro, com temas variados e linguagem informal, didática e prática.
- Cursos predominantemente básicos, com opção intermediária quando houver pré-requisitos. O intake pede título, ideia inicial, carga horária e materiais de referência. O motor propõe uma sequência simples de aulas, sem módulos, para aprovação.
- Cada hora de carga horária corresponde a aproximadamente 20 minutos de vídeo; a carga restante contempla apostila e exercício. Cada aula tem vídeo de 5 a 10 minutos e apresentação de 7 a 15 slides.
- Após aprovação do mapa, um comando inicia a produção de todas as aulas; os materiais de cada aula continuam separados para avaliação e correção. Após aprovação de todas as aulas, gerar automaticamente uma apostila única em PDF.
- Apostila objetiva, mais textual que os slides, com pontos de atenção, imagens e referências quando apropriado; sem exercícios ou glossário. As apresentações são entregues em PDF, com PowerPoint interno para a integração de vídeo.
- Identidade minimalista com área reservada para logotipo da instituição. Priorizar imagens que permitam reutilização e registrar referências; pedir material quando necessário.
- Usar o Video Generator existente, com avatar Billy na versão light gray e voz Kyle. Confirmar os identificadores e a disponibilidade de português brasileiro na integração antes de produzir.
- Gerar 50 questões por curso em texto. Cada questão tem 2 a 6 alternativas A–F, uma única linha `Resposta:` com letra existente e, preferencialmente, `Justificativa:`. Separar questões por uma linha em branco. A importação, sua pré-visualização e o certificado pertencem a outro sistema, fora do escopo do Prof Greg.
- O mesmo usuário acessa os dois ambientes; não há necessidade de permissões distintas por motor. Cursos e histórico devem permanecer separados por ambiente.

## Primeira etapa implementada

`tools/profissao_em_alta.py` calcula a meta de vídeo e o intervalo viável de aulas e valida bancos de 50 questões no formato acordado. A validação sinaliza justificativas ausentes sem rejeitar a questão. Esses recursos ainda não estão conectados à interface nem à produção automática. Para uso local: `python3 tools/profissao_em_alta.py planejar 4` ou `python3 tools/profissao_em_alta.py validar-questoes caminho-do-arquivo.txt`.

## Cadastro inicial separado

A interface da BuildStak oferece um link para o ambiente inicial do Profissão em Alta. Nesse ambiente, é possível cadastrar nome, ideia, carga horária e nível e consultar a faixa prevista de aulas. Os cadastros ficam em `runs/_profissao_em_alta/`, separados das listas e da produção BuildStak. Essa etapa ainda não inclui anexos, mapa, produção ou validação de questões na interface. A seleção obrigatória após autenticação e o restante do fluxo permanecem pendentes.

## Mapa inicial

O ambiente permite solicitar um mapa ao modelo configurado para arquitetura de curso e aprová-lo. O resultado só é salvo se a soma dos vídeos corresponder à meta e cada aula tiver de 5 a 10 minutos. Um mapa salvo não é sobrescrito por nova solicitação. A geração usa exclusivamente o título e a ideia inicial neste estágio: o envio de referências, edição/regeneração do mapa, o processamento em fila e as etapas posteriores ainda não foram integrados. A solicitação ao modelo é síncrona e pode demorar; consumo de API depende da configuração existente.

## Referências e rascunhos textuais

A interface aceita PDF com texto selecionável, DOCX, TXT e Markdown (até 20 MB por arquivo), antes de gerar o mapa. Os originais e os textos extraídos ficam no curso isolado. PDFs digitalizados sem texto precisam de OCR externo; o servidor precisa de `pypdf` disponível no runtime configurado. O modelo recebe trechos limitados (até 6.000 caracteres por arquivo e 30.000 no total), não necessariamente todas as referências completas. A geração de rascunhos textuais das aulas exige mapa aprovado, usa esses trechos e valida de 7 a 15 slides com conteúdo e narração. Uma tentativa posterior preserva rascunhos já salvos. A produção é síncrona e ainda não usa a fila existente. Não há ainda aprovação de rascunhos, arquivos de apresentação, imagens, apostila, geração de questões ou integração de vídeos para este motor.

## Aprovação textual e banco de questões

O operador pode revisar e aprovar o texto de cada aula individualmente. Esta aprovação não equivale à aprovação de uma apresentação, pois os arquivos visuais ainda não são gerados. Após a aprovação textual de todas as aulas do mapa, é possível gerar 50 questões, visualizá-las e baixar o texto. O servidor verifica o número de questões e o formato antes de salvar; questões semanticamente incorretas ainda exigem revisão humana. O banco existente não é sobrescrito. A geração depende da API configurada e ainda é síncrona.

O gerador de vídeos existente usa a configuração e as regras da BuildStak. A integração com Billy e Kyle requer configuração e validação próprias; não foi conectada ao novo motor.

## Configuração inicial de vídeo

O Profissão em Alta usa as mesmas credenciais de API já existentes no ambiente, sem duplicar segredos. Seu perfil é separado em `workspace/config/aistudios-profissao-em-alta.json`. Uma consulta somente de leitura ao catálogo da conta confirmou um avatar chamado Billy com ID `AG953103185`; a variante light gray ainda não foi confirmada. A identidade e disponibilidade da voz Kyle em português brasileiro e a forma de selecioná-la na integração ainda precisam ser verificadas. O fluxo permanece bloqueado até que a implementação selecione e verifique a voz, independentemente do conteúdo do arquivo de configuração.

## Apresentações e apostila: primeira versão

Após aprovar os textos de todas as aulas, o operador pode gerar, para cada uma, um PowerPoint com narração nas notas e um PDF de apresentação. Os arquivos são gerados em diretórios isolados e o sistema impede aprovação de arquivos alterados depois da geração. A aprovação de cada apresentação é independente; após a última aprovação, a apostila textual em PDF é gerada automaticamente a partir das narrações. Se a geração falhar, há uma ação para tentar novamente. A primeira versão tem visual minimalista e área reservada para o logotipo nas apresentações, mas ainda não incorpora imagens, diagramas ou uma elaboração editorial específica para apostila. É necessário revisar os arquivos antes de uso. O renderizador requer `python-pptx` e `reportlab` no Python configurado (`PROFGREG_RENDER_PYTHON` ou runtime incluído, quando presente).

A pessoa responsável confirmou que a voz Kyle funciona em português brasileiro e que Billy só possui a variante light gray. A forma de selecionar e verificar Kyle pela API Docs-to-Video permanece sem confirmação; vídeos continuam bloqueados no Profissão em Alta.

## Imagens e diagramas

Novos rascunhos de aulas podem conter diagramas de sequência com dois a quatro passos. Imagens PNG e JPEG podem ser enviadas como referência antes da geração do mapa e selecionadas para slides antes da aprovação do texto. O gerador incorpora os visuais selecionados às apresentações e à apostila, verificando a integridade das imagens no momento de renderizar. Uma imagem selecionada substitui o diagrama do mesmo slide. Cursos com mapa já criado ainda não permitem acrescentar referências, e rascunhos e apresentações existentes não são alterados automaticamente. A busca e a verificação de direitos de imagens na internet ainda não foram integradas; não há atribuição automática de fontes de imagem.

A documentação pública da AI Studios descreve um gerador de áudio separado que recebe identificador de voz e tipo, mas não estabelece como selecionar essa voz no Docs-to-Video nem fornece o identificador de Kyle. A voz segue bloqueada até que esses dados sejam confirmados e a integração possa validar o resultado; não foi gerado vídeo remoto de teste.

## Verificação da API v3

O App ID informado pela pessoa responsável corresponde à credencial existente; a chave de usuário também está configurada, sem cópia no repositório. A autenticação v3 e uma consulta somente de leitura aos projetos da conta foram bem-sucedidas. O catálogo da API identificou Billy como `AG953103185`. A documentação pública do Docs-to-Video permite indicar o identificador do avatar em `options.model`, mas não documenta um campo para selecionar uma voz separada nessa operação. A API v3 também documenta edição por cena e geração de áudio por identificador de voz; os materiais consultados não identificam Kyle nem mostram como aplicar essa voz ao projeto Docs-to-Video. Não foi gerado nem modificado projeto remoto nesta verificação.

## Decisão: voz padrão para o novo motor

A pessoa responsável autorizou usar a voz padrão do AI Studios para português com Billy, seguindo a configuração utilizada na BuildStak. O perfil separado registra essa escolha, sem ID de voz específico. As opções preparadas para Docs-to-Video usam `language: pt`, o ID de Billy e orientações de ensino para o público brasileiro; a API pode escolher a voz e o sotaque e estes ainda não foram ouvidos em um teste real. A preparação das opções, por si só, não envia vídeos: a conexão desse perfil ao envio, à validação e à fila do Profissão em Alta ainda precisa ser implementada. A configuração da BuildStak permanece independente.

## Integração de vídeo na fila

O Profissão em Alta pode solicitar um vídeo por apresentação aprovada. A fila verifica a integridade do PowerPoint e usa o perfil isolado Billy com voz padrão e idioma `pt`, mantendo os controles da BuildStak. O fluxo salva o ID do projeto antes de acompanhar a criação e impede repetição automática caso a resposta de criação ou exportação seja incerta. O vídeo só é disponibilizado após a verificação do avatar e o retorno de uma URL de exportação. A confirmação auditiva do sotaque depende de ouvir o vídeo; o código `pt` da API não garante, por si só, que seja português brasileiro.

## Resultado do teste real de Billy

Em 14/11/2026, uma apresentação sintética aprovada foi enviada ao Docs-to-Video em português usando o avatar Billy e a voz padrão. A criação do projeto iniciou, mas após permanecer em 50% a API retornou HTTP 400 e código 9999. A mensagem técnica identifica `MultipleAudioRenewParam`, com `scripts.0.background_id` ausente (`None`) na geração de áudio do serviço. Não houve exportação nem confirmação auditiva. O projeto remoto e o estado local foram preservados. A emissão de novos vídeos pela interface permanece bloqueada até confirmar com a AI Studios como fornecer ou resolver esse identificador para Billy no Docs-to-Video e validar um teste; não se deve presumir que a causa seja o idioma ou a voz. A documentação pública do Docs-to-Video consultada não lista `background_id` como opção de entrada.
