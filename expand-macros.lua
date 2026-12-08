-- Expand the lab macros in math for outputs that have no TeX engine and no
-- MathJax, such as EPUB and Word.
--
-- HTML pages get the macros from a JavaScript loader (macros-header.html), and
-- PDF gets them in the LaTeX preamble. Pandoc converts math for EPUB, Word and
-- the other formats itself, with its TeX math reader (texmath), and that
-- reader knows only standard LaTeX. So a book or website that loads the macros
-- only through include-in-header prints raw TeX such as `\Normal\paren{...}`
-- in those outputs, and Pandoc warns "Could not convert TeX math" for each
-- formula.
--
-- Pandoc's markdown reader does expand \providecommand, \newcommand and \def
-- definitions that appear in the same document. This filter uses that: it
-- reads macros.qmd (the copy beside this filter) together with every formula
-- of the page in one call to pandoc.read, and puts the expanded text back in
-- place of each formula. A page that already includes macros.qmd with the
-- include shortcode is expanded a second time, which changes nothing.
--
-- Use it in the formats that need it, in _quarto.yml or a page's front
-- matter, before docx-vecf.lua (which needs the expanded text):
--   format:
--     epub:
--       html-math-method: mathml
--       filters:
--         - macros/expand-macros.lua
--         - macros/docx-vecf.lua
--     docx:
--       filters:
--         - macros/expand-macros.lua
--         - macros/docx-vecf.lua
--
-- Do not use it for HTML or PDF: those already load the macros, and docx-vecf
-- is not meant for them.

-- This filter's own directory, which holds macros.qmd and brace-group.lua.
local DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local group_end = dofile(DIR .. "brace-group.lua").group_end

local MACROS_FILE = DIR .. "macros.qmd"

local function read_definitions()
  local file = io.open(MACROS_FILE, "r")
  if not file then
    error("expand-macros.lua: cannot read " .. MACROS_FILE)
  end
  local text = file:read("a")
  file:close()
  return text
end

-- texmath drops the argument of \mathop when it holds an accent: the macros
-- \ph and \hse print `\mathop{\hat{...}}\nolimits`, and texmath gives an empty
-- operator, with no warning, so the hat and its letter vanish from EPUB and
-- Word. \operatorname{...} keeps them and keeps the operator spacing, so each
-- braced \mathop (with the \nolimits after it, if any) becomes one.
local MATHOP = "\\mathop{"
local NOLIMITS = "\\nolimits"

local function replace_mathop(text)
  local out = {}
  local pos = 1
  while true do
    local s = text:find(MATHOP, pos, true)
    if not s then
      break
    end
    local open = s + #MATHOP - 1
    local stop = group_end(text, open)
    if not stop then
      break
    end
    table.insert(out, text:sub(pos, s - 1))
    table.insert(out, "\\operatorname" .. text:sub(open, stop - 1))
    pos = stop
    if text:sub(pos, pos + #NOLIMITS - 1) == NOLIMITS
      and not text:sub(pos + #NOLIMITS, pos + #NOLIMITS):match("%a") then
      pos = pos + #NOLIMITS
    end
  end
  table.insert(out, text:sub(pos))
  return table.concat(out)
end

-- Every formula is sent as display math, which may start or end with a space
-- and may span lines. A blank line would end the paragraph, so it is closed up.
local function as_display(text)
  return "$$" .. text:gsub("\n%s*\n", "\n") .. "$$"
end

-- The Math elements of a document read from `markdown`, in order.
local function read_math(markdown)
  local found = {}
  pandoc.read(markdown, "markdown"):walk({
    Math = function(m)
      table.insert(found, m.text)
    end,
  })
  return found
end

function Pandoc(doc)
  local formulas = {}
  doc:walk({
    Math = function(m)
      table.insert(formulas, m.text)
    end,
  })
  if #formulas == 0 then
    return nil
  end

  local definitions = read_definitions()
  local blocks = {}
  for i, text in ipairs(formulas) do
    blocks[i] = as_display(text)
  end
  local expanded = read_math(definitions .. "\n\n" .. table.concat(blocks, "\n\n"))

  -- One formula that does not come back as one Math element (for example,
  -- one that contains `$$`) would shift every later formula, so in that case
  -- each formula is read on its own.
  if #expanded ~= #formulas then
    expanded = {}
    for i, text in ipairs(formulas) do
      local one = read_math(definitions .. "\n\n" .. as_display(text))
      -- Unexpanded math is left for Pandoc to warn about, as before.
      expanded[i] = #one == 1 and one[1] or text
    end
  end

  local i = 0
  return doc:walk({
    Math = function(m)
      i = i + 1
      local text = replace_mathop(expanded[i])
      if text ~= m.text then
        m.text = text
        return m
      end
      return nil
    end,
  })
end
