-- Word and EPUB fallback for the vector mark (\vecf and the macros built on
-- it, such as \vx and \vbeta).
--
-- Pandoc's math converter (texmath) turns TeX into native Word math, and it
-- cannot read the tilde-under that \vecf draws with \smash, \raise and
-- \hbox. It prints such math as raw source, such as
-- `\mathord{\smash[b]{\underset{...`, in place of each vector (#337).
-- It cannot read any under-accent (\underset, \underline, \underbrace) either,
-- and converts only over-accents such as \tilde, which Word draws natively.
--
-- So in Word output, this filter rewrites each expanded tilde-under vector to
-- the over-accent \tilde{...}. The tilde sits above the letter instead of
-- below it.
--
-- EPUB output with MathML (Quarto's EPUB default) meets the same \smash, but
-- MathML can draw an under-accent, so there the filter keeps the tilde under
-- the letter as \underset{\sim}{...}. HTML, slides and PDF are not changed.
--
-- Pandoc's markdown reader expands the \providecommand definitions of a page
-- that includes macros.qmd, so Math elements reach this filter with \vecf
-- already expanded to the form below.
--
-- Use it in a page's front matter:
--   format:
--     docx:
--       filters:
--         - latex-macros/docx-vecf.lua
--     epub:
--       filters:
--         - latex-macros/docx-vecf.lua
--
-- A book or website that loads the macros through include-in-header, not the
-- include shortcode, lists expand-macros.lua before this filter, so that the
-- Math elements are expanded first (see expand-macros.lua).

-- The tilde-under vector as the reader expands it:
-- VECF_OPEN <arg>} VPHANTOM <arg>}}
local VECF_OPEN = "\\mathord{\\smash[b]{\\underset{\\raise.3ex"
  .. "\\hbox{$\\scriptstyle\\sim$}}{"
local VPHANTOM = "}\\vphantom{"

-- brace-group.lua sits beside this filter.
local SELF = debug.getinfo(1, "S").source:match("^@(.+)$")
if not SELF then
  error("docx-vecf.lua: run it as a filter file, so it can find brace-group.lua beside it")
end
local group_end = dofile(
  pandoc.path.join({ pandoc.path.directory(SELF), "brace-group.lua" })
).group_end

-- Replace each expanded tilde-under vector with \tilde{<arg>}, or with
-- \underset{\sim}{<arg>} when `under` is true, matching braces so an argument
-- such as \hat{\Noise} is handled.
local function replace_vecf(text, under)
  local out = {}
  local pos = 1
  while true do
    local s = text:find(VECF_OPEN, pos, true)
    if not s then
      break
    end
    local arg_open = s + #VECF_OPEN - 1
    local arg_end = group_end(text, arg_open)
    local after = arg_end and text:sub(arg_end, arg_end + #VPHANTOM - 1)
    local ph_end = after == VPHANTOM
      and group_end(text, arg_end + #VPHANTOM - 1)
    if not ph_end or text:sub(ph_end, ph_end) ~= "}" then
      -- Not a well-formed tilde-under vector: keep this opening as it is
      -- and go on scanning after it.
      table.insert(out, text:sub(pos, s + #VECF_OPEN - 1))
      pos = s + #VECF_OPEN
    else
      local arg = text:sub(arg_open + 1, arg_end - 2)
      local before = text:sub(1, s - 1)
      local in_accent = (before:match("\\hat{$") or before:match("\\widehat{$"))
        and text:sub(ph_end + 1, ph_end + 1) == "}"
      table.insert(out, text:sub(pos, s - 1))
      -- Word cannot convert a second accent on the same letter, so there
      -- the vector mark is dropped and the other accent (such as the hat of
      -- an estimate) is kept. Word cannot convert an accent over a script
      -- either, so for a letter with a subscript or superscript, such as
      -- \vecf{\varepsilon_{i}}, the tilde goes over the base letter.
      local has_accent = arg:match("^\\hat{") or arg:match("^\\widehat{")
        or arg:match("^\\bar{") or arg:match("^\\dot{")
        or arg:match("^\\tilde{") or arg:match("^\\widetilde{")
      local inner = arg
      if group_end(arg, 1) == #arg + 1 and arg:sub(1, 1) == "{" then
        inner = arg:sub(2, -2)
      end
      local base, scripts = inner:match("^(\\%a+)([_^].*)$")
      if under then
        table.insert(out, "\\mathord{\\underset{\\sim}{" .. arg .. "}}")
      elseif has_accent or in_accent then
        table.insert(out, arg)
      elseif base then
        table.insert(out, "\\tilde{" .. base .. "}" .. scripts)
      elseif inner:find("{", 1, true) then
        table.insert(out, arg)
      else
        table.insert(out, "\\tilde{" .. inner .. "}")
      end
      pos = ph_end + 1
    end
  end
  table.insert(out, text:sub(pos))
  return table.concat(out)
end

function Math(m)
  local under = string.match(FORMAT, "epub") ~= nil
  if not under and not string.match(FORMAT, "docx") then
    return nil
  end
  local text = replace_vecf(m.text, under)
  if text ~= m.text then
    m.text = text
    return m
  end
  return nil
end
