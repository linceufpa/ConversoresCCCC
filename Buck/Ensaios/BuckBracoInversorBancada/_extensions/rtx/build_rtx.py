"""Gera _extensions/rtx/rtx.scss a partir de nova.scss + TemaRTx.scss.

Substitui as camadas visuais da Nova (fundo papel, tipografia serifada,
cabeçalho com filete, capa, listas, código, tabelas, blocos, encerramento)
pelas do TemaRTx, mantendo todo o motor de recursos da Nova.
"""
import re, sys, pathlib

nova = pathlib.Path(sys.argv[1]).read_text().split("\n")
tema = pathlib.Path(sys.argv[2]).read_text()
out = pathlib.Path(sys.argv[3])

logo = re.search(r'url\("data:image/png;base64,[^"]+"\)', tema).group(0)

L = lambda a, b: nova[a - 1:b]          # linhas 1-based inclusivas

DEFAULTS = r'''/*-- scss:defaults --*/

// =====================================================================
// RTx — tema revealjs (16:9, 1600x900) para aulas e palestras.
// Visual do TemaRTx (fundo branco, Roboto/Lato/Fira Code, espaçamentos,
// blocos com rótulo, capa com logo) + recursos da Nova (equações
// explicadas com cores, definição de variáveis, derivações, consolidação,
// painéis, animações, morph, anotações, quiz, citações, acessibilidade).
//
// Papel das cores
//   azul UFPA ($navy)   → estrutura: títulos, capa, seções
//   vermelho UFPA       → acentos pequenos (nº da seção, marcas)
//   paleta $eq-colors   → só para o conteúdo (equações, curvas)
// =====================================================================

// --- Fundo e tinta (TemaRTx) ---
// Os nomes $paper* vêm da Nova (usados pelas regras dos recursos); aqui o
// "papel" é branco, como no TemaRTx.
$paper: #FFFFFF;
$paper-deep: #F0F3F7;     // blocos de código ($code-block-bg do TemaRTx)
$paper-dark: #F5F7FA;     // listras de tabela, fundos alternativos
$ink: #222222;            // texto principal
$muted: #6C757D;          // texto secundário ($secondary do TemaRTx)
$grey: #555555;           // subtítulo da capa
$faint: #C5CCD6;          // termos "apagados" no foco das equações
$rule: #D6DCE5;           // filetes

// --- Paleta acadêmica (TemaRTx) ---
$navy: #1B365D;           // $primary
$navy-soft: #4A6FA5;
$accent: #4A6FA5;
$rose: #B23A48;           // vermelho UFPA
$wine: #96263A;
$gold: #E8C547;           // $highlight-color
$green: #2E7D32;          // $success
$orange: #E65100;         // $warning-color
$info: #0277BD;

// --- Paleta das equações explicadas (a–h) — a mesma da Nova ---
$eq-colors: (
  a: #7B4FD0,   // roxo
  b: #2E9C6B,   // verde
  c: #D2457E,   // rosa
  d: #3A6EDB,   // azul
  e: #D0473B,   // vermelho
  f: #2795B0,   // ciano
  g: #D27A22,   // laranja
  h: #7A8A1C    // oliva
);

// --- Tipografia (TemaRTx) ---
// $font-serif é o nome herdado da Nova para a fonte "de destaque"
// (títulos, texto das equações, consolidação); no RTx é a Lato.
$font-serif: "Lato", "Helvetica Neue", Arial, sans-serif;
$font-sans: "Roboto", "Helvetica Neue", Arial, sans-serif;
$font-mono: "Fira Code", "JetBrains Mono", Menlo, monospace;

// --- Tamanhos e espaçamentos (TemaRTx) ---
$slide-font-size-root: 38px;
$spacing-xxs: 0.25 * $slide-font-size-root;
$spacing-xs: 0.5 * $slide-font-size-root;
$spacing-sm: 0.75 * $slide-font-size-root;
$spacing-md: 1 * $slide-font-size-root;
$spacing-lg: 1.5 * $slide-font-size-root;
$spacing-xl: 2 * $slide-font-size-root;
$spacing-xxl: 3 * $slide-font-size-root;

// --- Variáveis do Quarto/revealjs ---
$body-bg: $paper;
$body-color: $ink;
$text-muted: $muted;
$link-color: $accent;
$selection-bg: lighten($muted, 30%);
$selection-color: $navy;
$font-family-sans-serif: $font-sans;
$font-family-monospace: $font-mono;

$presentation-font-size-root: $slide-font-size-root;
$presentation-line-height: 1.5;
$presentation-heading-font: $font-serif;
$presentation-heading-color: $navy;
$presentation-heading-font-weight: 600;
$presentation-heading-text-transform: none;
$presentation-heading-letter-spacing: normal;
$presentation-heading-line-height: 1.2;
$presentation-h1-font-size: 2.3 * $slide-font-size-root;
$presentation-h2-font-size: 1.85 * $slide-font-size-root;
$presentation-h3-font-size: 1.1 * $slide-font-size-root;
$presentation-h4-font-size: 1 * $slide-font-size-root;
$presentation-block-margin: 18px;
$presentation-slide-text-align: left;
$presentation-font-smaller: 0.8em;

$code-block-bg: $paper-deep;
$code-block-border-color: $paper-deep;
$code-block-font-size: 0.78 * $slide-font-size-root;
$code-output-bg: #F8F9FA;

// --- Geometria do slide (pixels do canvas 1600x900) ---
// Equivale às bordas dos decks TemaRTx (revealjs com margin 0.1).
$pad-top: 40px;
$pad-side: 80px;
$pad-bottom: 54px;        // espaço para o rodapé discreto
'''.split("\n")

IMPORT = ('@import url("https://fonts.googleapis.com/css2?family=Roboto:ital,wght@0,300;0,400;0,500;0,700;1,300;1,400'
          '&family=Lato:ital,wght@0,400;0,700;1,400&family=Fira+Code:wght@400;600&display=swap");')

HEADER = r'''// Cabeçalho do slide (TemaRTx): título centralizado em Lato, sem filete.
// A trilha da seção (.nova-crumb, montada pelo JS) fica oculta; com
// `rtx-crumb: show` no YAML aparece discreta no canto superior direito.
.reveal .slide .nova-head {
  display: block;
  position: relative;
  margin: 0;
}

.reveal .slide h2 {
  font-family: $font-serif;
  font-weight: 600;
  font-size: $presentation-h2-font-size;
  line-height: 1.2;
  color: $navy;
  margin: 0 0 $spacing-xl 0;
  padding: 0;
  text-align: center;
}

.reveal .slide .nova-crumb { display: none; }
html.rtx-crumb .reveal .slide .nova-crumb {
  display: block;
  position: absolute;
  top: -28px;
  right: 0;
  max-width: 420px;
  font-family: $font-sans;
  font-size: 16px;
  font-weight: 500;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba($rose, 0.8);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  .num { color: rgba($rose, 0.5); margin-right: 0.6em; }
}

.reveal .slide h3 {
  font-family: $font-serif;
  font-weight: normal;
  font-size: $presentation-h3-font-size;
  color: $muted;
  padding-left: $spacing-xs;
  margin: 0.4em 0 0.25em;
}

.reveal .slide h4 {
  font-family: $font-serif;
  font-weight: normal;
  color: $accent;
  margin-top: 0;
}
'''.split("\n")

CAPA = r'''// =====================================================================
// Capa (TemaRTx): logo no topo, título em Lato, subtítulo cinza, autores
// =====================================================================

.reveal .slides section#title-slide {
  display: flex !important;
  flex-direction: column;
  justify-content: flex-start;
  align-items: center;
  text-align: center;
  padding: 45px 120px 60px !important;

  // Logo UFPA embutido (não depende do caminho do projeto)
  &::before {
    content: "";
    display: block;
    flex: none;
    width: 155px;
    height: 199px;
    margin-bottom: 40px;
    background: $logo center / contain no-repeat;
  }

  .title {
    font-family: $font-serif;
    font-weight: 600;
    font-size: 2.0em;
    line-height: 1.2;
    color: $navy;
    margin: 0 0 0.5em;
    padding: 0;
  }

  .subtitle {
    font-family: $font-serif;
    font-weight: 400;
    font-size: 1.4em;
    line-height: 1.2;
    color: $grey;
    margin: 0 0 1.5em;
  }

  .quarto-title-authors {
    display: flex;
    justify-content: center;
    gap: 80px;
    margin-top: 2em;
    font-size: 1em;
  }

  .quarto-title-author-email,
  .date { display: none; }
}

// Logo antigo passado via title-slide-attributes: já está no ::before
.reveal .backgrounds > .slide-background:first-child .slide-background-content {
  background-image: none !important;
}
'''.split("\n")

LISTS = r'''// Listas (TemaRTx): marcadores padrão, recuo e espaçamento confortáveis
.reveal ul {
  list-style-type: disc;
  margin-left: $spacing-sm;
  padding-left: $spacing-sm;
}
.reveal ol {
  list-style-type: decimal;
  margin-left: $spacing-sm;
  padding-left: $spacing-sm;
}
.reveal ul li ul, .reveal ol li ol { font-size: 0.9em; }
.reveal .slide ul, .reveal .slide ol { line-height: 1.4; }
.reveal .slide ul li, .reveal .slide ol li { margin: 0.3em 0; }
.reveal .slide ul li ul li, .reveal .slide ol li ol li { margin: 0.1em 0; }
'''.split("\n")

CODE = r'''// =====================================================================
// Código (TemaRTx)
// =====================================================================

.reveal pre {
  margin: $spacing-xxs 0;
  width: 100%;
  background-color: $code-block-bg;
  border-radius: 6px;
  box-shadow: none;
  font-family: $font-mono;
  font-size: $code-block-font-size;
  line-height: 1.4;
  overflow: auto;
  border: 0;
}
.reveal pre code {
  font-size: inherit;
  background-color: $code-block-bg;
  border-radius: 6px;
  padding: $spacing-md;
  max-height: 600px;
  white-space: pre-wrap;
  color: $ink;
  border: 0;
}
.reveal div.sourceCode {
  border: 0;
  border-radius: 6px;
  background: $code-block-bg;
  margin-bottom: 0;
}
.reveal code { font-family: $font-mono; }
.reveal p code, .reveal li code, .reveal td code {
  font-size: 0.8em;
  padding: 0 4px;
  border-radius: 6px;
  background: $code-block-bg;
}
.reveal pre.code-wrapper code .line-number { color: #A8B0BC; }

// Saída do código: fundo claro com filete azul à esquerda
.reveal div.cell-output-stdout pre,
.reveal div.cell-output pre {
  background-color: $code-output-bg;
  border-left: 3px solid $accent;
  border-radius: 0 6px 6px 0;
  code { background: transparent; color: $ink; }
}
.reveal div.sourceCode + div.cell-output pre {
  margin-top: 0;
  border-radius: 0 0 6px 6px;
  border-top: 1px solid rgba($accent, 0.2);
}
.reveal div.cell-output { margin-bottom: $spacing-xs; }
.reveal .cell .sourceCode + .cell-output-display { margin-top: $spacing-xs; }

// Rótulo do arquivo: [```{.python filename="x.py"}]
.reveal .code-with-filename .code-with-filename-file {
  background: transparent;
  border: none;
  padding: 0 0 4px;
  font-family: $font-sans;
  font-size: 16px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: $accent;
  pre { background: transparent; }
}
.reveal .code-copy-button { opacity: 0.35; &:hover { opacity: 1; } }

// Código ao lado do resultado (output-location: column) ou em colunas
.reveal .columns pre, .reveal .output-location-column pre { font-size: 26px; }
.reveal .columns pre code, .reveal .output-location-column pre code { max-height: 700px; }
'''.split("\n")

TABLES = r'''// =====================================================================
// Tabelas (TemaRTx): cabeçalho azul-claro em versalete, linhas listradas
// =====================================================================

.reveal table {
  width: 85%;
  margin: $spacing-sm auto;
  border-collapse: collapse;
  font-family: $font-sans;
  font-size: 0.75em;
  font-variant-numeric: tabular-nums;

  caption, & + .table-caption {
    font-style: italic;
    color: $muted;
    font-size: 0.85em;
    caption-side: top;
    padding-bottom: 10px;
  }
  tr:nth-child(even) { background-color: $paper-dark; }
  th {
    text-align: left;
    background-color: $rule;
    color: $ink;
    padding: $spacing-xs;
    border-bottom: 2px solid $muted;
    font-weight: bold;
    text-transform: uppercase;
  }
  td {
    padding: $spacing-xs;
    border-bottom: 1px solid lighten($muted, 20%);
    color: $ink;
    vertical-align: middle;
  }
}
// Destaque de célula: [**valor**]{.hl}
.reveal .hl {
  background: rgba($gold, 0.35);
  border-radius: 4px;
  padding: 0.05em 0.35em;
}
'''.split("\n")

BLOCKS = r'''// =====================================================================
// Blocos (TemaRTx)
//   Personalizados: .callout-definition/-theorem/-example/-insight/-question
//   (rótulo fixo com ícone; complemento opcional com label="...")
//   Quarto: .callout-note/-tip/-warning/-important/-caution (desenho padrão)
// =====================================================================

@mixin rtx-block($color, $label, $alpha: 0.08) {
  border-left-color: $color;
  background-color: rgba($color, $alpha);
  &::before { content: $label; color: $color; }
  &[data-label]::before { content: $label " · " attr(data-label); }
  &[title]::before { content: $label " · " attr(title); }
}

.reveal .callout-example, .reveal .callout-question, .reveal .callout-insight,
.reveal .callout-definition, .reveal .callout-theorem {
  padding: $spacing-xxs $spacing-sm;
  margin: $spacing-xxs 0;
  border-left: 5px solid;
  border-radius: 6px;
  position: relative;
  text-align: left;
  p { margin: 0; }
  &::before {
    display: flex;
    align-items: center;
    font-weight: bold;
    font-size: 1em;
    margin-bottom: 0.1em;
  }
}
.reveal .callout-example    { @include rtx-block($green, "📚 Exemplo"); }
.reveal .callout-question   { @include rtx-block($orange, "❓ Pergunta"); }
.reveal .callout-insight    { @include rtx-block($info, "💡 Insight"); }
.reveal .callout-definition { @include rtx-block($navy, "📘 Definição", 0.06); }
.reveal .callout-theorem    { @include rtx-block($info, "📐 Teorema", 0.06); }

// Callouts do Quarto: desenho padrão, mais compacto
.reveal div.callout { border-radius: 0; }
.reveal div.callout.callout-style-default,
.reveal div.callout.callout-style-simple { border: solid lighten($muted, 20%) 1px; }
.reveal div.callout.callout-style-simple div.callout-title,
.reveal div.callout.callout-style-default div.callout-title { font-size: 1.1em; }
.reveal div.callout.callout-style-simple div.callout-content,
.reveal div.callout.callout-style-default div.callout-content { font-size: 0.95em; }
.reveal div.callout.callout-titled .callout-title p { margin-top: 0.2em; margin-bottom: 0; }
.reveal div.callout.callout-titled .callout-body > .callout-content > :last-child { margin-bottom: 0.1em; }
.reveal div.callout.callout-style-simple .callout-icon::before,
.reveal div.callout.callout-style-default .callout-icon::before {
  height: 1em; width: 1em; background-size: 0.95em 0.95em;
}
.reveal div.callout.callout-titled .callout-icon::before { margin-top: 0.25em; }
.reveal div.callout-note.callout-style-default .callout-title { background-color: lighten($accent, 35%); }
'''.split("\n")

ENC = r'''// =====================================================================
// Encerramento (TemaRTx)
// =====================================================================

.reveal .slides section.encerramento {
  display: flex !important;
  flex-direction: column;
  justify-content: center !important;
  align-items: center !important;
  text-align: center;

  h2 { display: none; }
  img, .encerramento-logo {
    width: 190px !important;
    height: auto !important;
    max-width: 190px !important;
    max-height: 245px !important;
    margin: 0 auto $spacing-md auto;
    border-radius: 0;
  }
  p { margin: 0.2em 0; color: $accent; text-align: center; }
  .encerramento-nome, .encerramento-nome a {
    color: $navy !important;
    font-weight: bold;
    font-size: 1.25em;
    text-decoration: none !important;
  }
  .encerramento-ufpa { color: $ink; }
  .encerramento-campus { color: $accent; }
  .encerramento-email, a.encerramento-email { font-size: 0.7em; }
}
'''.split("\n")

COMPAT = r'''
// Derivação: a fonte-base do RTx (38px) é maior que a da Nova (34px);
// equações um pouco menores para caberem nas colunas lhs | rhs | porquê
.reveal .deriv {
  .lhs, .rhs { font-size: 1.07em; }
  .why { font-size: 26px; }
}
// Consolidação em em: acompanha .small-slide
.reveal .takeaway { font-size: 1.1em; margin-top: 24px; }
// Cores e fontes lidas pelas animações em canvas (anims/nova-anim.js)
:root {
  --anim-ink: #{$ink};
  --anim-muted: #{$muted};
  --anim-grey: #{$grey};
  --anim-rule: #{$rule};
  --anim-faint: #{$faint};
  --anim-rose: #{$rose};
  --anim-serif: "Lato", "Helvetica Neue", Arial, sans-serif;
  --anim-sans: "Roboto", "Helvetica Neue", Arial, sans-serif;
}
// #####################################################################
// COMPATIBILIDADE COM OS DECKS TemaRTx
// Classes do TemaRTx que continuam valendo, para migrar um deck antigo
// trocando só o `format:`.
// #####################################################################

// Texto justificado nos slides de conteúdo (títulos, capa e figuras não)
.reveal .slides section:not(#title-slide):not(.encerramento):not(.title-slide) {
  > p, > ul > li, > ol > li { text-align: justify; hyphens: auto; }
  p:has(> img:only-child) { text-align: center; }
  // parágrafo com equação em destaque: justificar abre buracos
  p:has(.math.display), p:has(mjx-container[display]) { text-align: left; }
  // blocos são estreitos: justificar abre buracos entre as palavras
  [class*="callout"] p { text-align: left; hyphens: manual; }
}

// Definição de variáveis em lista lateral: símbolo à esquerda (coluna de
// largura --defs-sym), descrição em recuo pendurado. Recuo e não grid: a
// descrição pode ter negrito, links etc. sem quebrar o alinhamento.
// (na Nova o seletor `.eqx-defs > li` não alcançava a <ul> do Pandoc)
.reveal .eqx .eqx-defs ul {
  --defs-sym: 4.2em;
  list-style: none;
  margin: 0;
  padding: 0;
  > li {
    padding: 0.28em 0 0.28em calc(var(--defs-sym) + 0.6em);
    margin: 0;
    border-bottom: 1px solid $rule;
    text-align: left;
    > span:first-child {
      display: inline-block;
      width: var(--defs-sym);
      margin-left: calc(-1 * var(--defs-sym) - 0.6em);
      margin-right: 0.6em;
      text-align: right;
    }
  }
  > li:last-child { border-bottom: none; }
}

// Imagens com cantos suaves (fotos e figuras)
.reveal img { border-radius: 8px; }

// Tamanhos
.reveal .largest { font-size: 1.20em; }
.reveal .larger  { font-size: 1.50em; }
.reveal .large   { font-size: 1.25em; }
.reveal .smaller { font-size: 0.64em; }
.reveal .smallest { font-size: 0.512em; }
.reveal .small-slide { font-size: $presentation-font-smaller; }
.reveal .tiny-slide { font-size: 0.75em; }
.reveal .slide-code { font-size: 0.8em; }

// Alinhamento
.reveal .left   { display: block; text-align: left; }
.reveal .right  { display: block; text-align: right; }
.reveal .v-center { display: grid; align-items: center; height: 90%; }
.reveal .v-top    { display: grid; align-items: start; height: 90%; }
.reveal .v-bottom { display: grid; align-items: end; height: 90%; }
.reveal .columns { display: flex !important; align-items: center !important; }

// Ênfase
@mixin rtx-emph($c, $weight: bold, $style: normal) {
  background-color: rgba($c, 0.1);
  padding: $spacing-xxs;
  margin: $spacing-xxs 0;
  border-radius: 4px;
  color: $c;
  font-weight: $weight;
  font-style: $style;
}
.reveal .alert   { @include rtx-emph($navy); }
.reveal .note    { @include rtx-emph(darken($gold, 10%), normal, italic); }
.reveal .warning { @include rtx-emph($orange); }
.reveal .fg { color: $accent; font-weight: bold; }
.reveal .bg { background-color: $accent; padding: $spacing-xs $spacing-sm; border-radius: 4px; color: #fff; }
.reveal .highlight { background-color: $gold; color: $ink; padding: $spacing-xxs; border-radius: 2px; }

// Citação
.reveal .blockquote, .reveal blockquote {
  font-size: inherit;
  padding: 0 $spacing-md;
  color: $muted;
  border-left: 0.25rem solid $rule;
  box-shadow: none;
  background: none;
  margin-bottom: $spacing-md;
}
.reveal .slides section.quote-slide {
  color: $navy;
  font-size: 0.75em;
  text-align: center;
  blockquote { font-style: italic; color: $muted; border-left: 5px solid $navy; padding-left: 20px; }
}

// Slide de seção manual do TemaRTx (## Título {.section-slide})
.reveal .slides section.section-slide {
  display: flex !important;
  flex-direction: column;
  justify-content: flex-start !important;
  align-items: center;
  h1 {
    font-size: $presentation-h1-font-size;
    color: $navy;
    text-align: center;
    border-bottom: 3px solid $accent;
    padding-bottom: $spacing-md;
    display: inline-block;
  }
}
'''.split("\n")

res = []
res += DEFAULTS
res += ["$logo: " + logo + ";"]
res += L(85, 87) + [IMPORT] + L(89, 119)
res += HEADER
res += L(178, 235)
res += CAPA
res += L(308, 694)
res += LISTS + [""]
res += CODE + [""]
res += TABLES + [""]
res += BLOCKS + [""]
res += ENC + [""]
res += L(913, len(nova))
res += COMPAT
out.write_text("\n".join(res) + "\n")
print("ok", len(res), "linhas")
