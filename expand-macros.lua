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
local SELF = debug.getinfo(1, "S").source:match("^@(.+)$")
if not SELF then
  error("expand-macros.lua: run it as a filter file, so it can find macros.qmd beside it")
end
local DIR = pandoc.path.directory(SELF)
local group_end = dofile(pandoc.path.join({ DIR, "brace-group.lua" })).group_end

local MACROS_FILE = pandoc.path.join({ DIR, "macros.qmd" })

local function read_definitions()
  local file = io.open(MACROS_FILE, "r")
  if not file then
    error("expand-macros.lua: cannot read " .. MACROS_FILE)
  end
  local text = file:read("a")
  file:close()
  return text
end

-- texmath drops the argument of \mathop when it is an accented symbol: the
-- macros \ph and \hse print `\mathop{\hat{...}}\nolimits`, and texmath gives an
-- empty operator, with no warning, so the hat and its letter vanish from EPUB
-- and Word. \operatorname{...} keeps the hat and the letter (texmath then
-- leaves out the operator spacing), so each \mathop whose argument starts with
-- an accent becomes one, with the \nolimits after it, if any, dropped. Any
-- other \mathop, such as \mathop{\sum}\limits, is left alone.
local MATHOP = "\\mathop{"
local NOLIMITS = "\\nolimits"
local ACCENTS = {
  hat = true, widehat = true, tilde = true, widetilde = true, bar = true,
  overline = true, dot = true, ddot = true, check = true, breve = true,
  acute = true, grave = true, vec = true,
}

local function starts_with_accent(arg)
  local name = arg:match("^%s*\\(%a+)")
  return name ~= nil and ACCENTS[name] == true
end

local function replace_mathop(text)
  local out = {}
  local pos = 1
  local from = 1
  while true do
    local s = text:find(MATHOP, from, true)
    if not s then
      break
    end
    local open = s + #MATHOP - 1
    local stop = group_end(text, open)
    if not stop then
      break
    end
    if starts_with_accent(text:sub(open + 1, stop - 2)) then
      table.insert(out, text:sub(pos, s - 1))
      table.insert(out, "\\operatorname" .. text:sub(open, stop - 1))
      pos = stop
      if text:sub(pos, pos + #NOLIMITS - 1) == NOLIMITS
        and not text:sub(pos + #NOLIMITS, pos + #NOLIMITS):match("%a") then
        pos = pos + #NOLIMITS
      end
    end
    from = stop
  end
  table.insert(out, text:sub(pos))
  return table.concat(out)
end

-- texmath does not know \tbinom or \dbinom, so a formula that uses one stays
-- raw TeX in EPUB and Word, with a "Could not convert TeX math" warning.
-- \binom is the same binomial coefficient, and texmath converts it.
local function replace_binom(text)
  return (text:gsub("\\[td]binom%f[%A]", "\\binom"))
end

-- Each formula goes into the batch as display math, which may start or end
-- with a space and may span lines, after a numbered marker paragraph. The
-- closing $$ goes on a line of its own, so a formula that ends in `\$` or in a
-- `%` comment cannot swallow it. A blank line would end the paragraph, so
-- blank lines inside are closed up and trailing white space is dropped.
local MARKER = "EXPANDMACROSFORMULA"

-- `text` without trailing white space, except the space of a final control
-- space (`\ `), which is kept.
local function trim_end(text)
  local trimmed = text:gsub("%s+$", "")
  local backslashes = #trimmed:match("\\*$")
  if backslashes % 2 == 1 then
    trimmed = trimmed .. " "
  end
  return trimmed
end

local function batch_entry(i, text)
  local body = trim_end((text:gsub("\n%s*\n", "\n")))
  return MARKER .. i .. "\n\n$$" .. body .. "\n$$"
end

-- The Math texts that follow each marker in `doc`: result[i] holds those
-- after marker i.
local function math_by_marker(doc)
  local result = {}
  local current = nil
  for _, block in ipairs(doc.blocks) do
    local n = block.t == "Para" and pandoc.utils.stringify(block):match("^" .. MARKER .. "(%d+)$")
    if n then
      current = tonumber(n)
      result[current] = {}
    elseif current then
      block:walk({
        Math = function(m)
          table.insert(result[current], m.text)
        end,
      })
    end
  end
  return result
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

  local entries = { read_definitions() }
  for i, text in ipairs(formulas) do
    table.insert(entries, batch_entry(i, text))
  end
  local found = math_by_marker(pandoc.read(table.concat(entries, "\n\n"), "markdown"))

  local i = 0
  return doc:walk({
    Math = function(m)
      i = i + 1
      -- A formula that did not come back as exactly one Math element is left
      -- as it was, for Pandoc to warn about.
      local one = found[i]
      if not one or #one ~= 1 then
        return nil
      end
      local text = replace_binom(replace_mathop(trim_end(one[1])))
      if text ~= m.text then
        m.text = text
        return m
      end
      return nil
    end,
  })
end
