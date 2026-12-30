-- Print bracketed citations as numbers, [n], and in-text citations as
-- "Author [n]". Runs before citeproc with numeric-author.csl, whose citation
-- layout prints the author name before the number; this filter suppresses the
-- name in every citation except a narrative @key.
--
-- It also prints a citation's whole locator inside the brackets
-- (Morrison-Lab/gha#2686). citeproc ends a locator at the first text that is
-- not a label and its numbers, and prints the rest after the brackets, as in
-- "[1, Sec. 9.3], p. 449" or "[1], Theorem 2". Braces make it read all of the
-- text, so the filter adds them.

-- Each locator label that citeproc knows: its singular names, its plural names,
-- and the two forms that numeric-author.csl prints. The names are those of the
-- citeproc in Quarto 1.10.18. A label that a later citeproc adds needs a row here.
local LABELS = {}
for _, row in ipairs({
  { "book bk.", "books bks.", "Bk.", "Bks." },
  { "chapter chap. ch.", "chapters chaps.", "Ch.", "Ch." },
  { "column col.", "columns cols.", "Col.", "Cols." },
  { "figure fig.", "figures figs.", "Fig.", "Figs." },
  { "folio fol.", "folios fols.", "Fol.", "Fols." },
  { "issue no.", "nos.", "No.", "Nos." },
  { "line l.", "lines ll.", "L.", "Ll." },
  { "note n.", "notes nn.", "N.", "Nn." },
  { "opus op.", "opera opp.", "Op.", "Opp." },
  { "page p.", "pages pp.", "p.", "pp." },
  { "paragraph para. ¶", "paragraphs paras. ¶¶", "Para.", "Paras." },
  { "part pt.", "parts pts.", "Pt.", "Pts." },
  { "section sec. §", "sections secs. §§", "Sec.", "Secs." },
  { "s.v.", "s.vv.", "S.v.", "S.vv." },
  { "verse v.", "verses vv.", "V.", "Vv." },
  { "volume vol.", "volumes vols.", "Vol.", "Vols." },
}) do
  for name in row[1]:gmatch("%S+") do LABELS[name] = { row[3], row[4], row[3] } end
  for name in row[2]:gmatch("%S+") do LABELS[name] = { row[3], row[4], row[4] } end
end

local NBSP = "\u{a0}"
local EN_DASH = "\u{2013}"
local JOINS = { ["and"] = true, ["to"] = true, ["&"] = true, [EN_DASH] = true }

-- Whether a word is a number, such as "9.3", "A.2", "B1" or "iv", but not "2nd".
local function is_number(word)
  if word:find("%dst$") or word:find("%dnd$") or word:find("%drd$") or word:find("%dth$") then return false end
  return word:find("^%a?%.?%d") ~= nil or word:lower():find("^[ivxlcdm]+$") ~= nil
end

-- Whether a word is a range of numbers, such as "449-450" or "iv-vi".
local function is_range(word)
  local from, to = word:gsub(EN_DASH, "-"):match("^([%w.]+)%-([%w.]+)$")
  return from ~= nil and is_number(from) and is_number(to)
end

-- The label that starts a locator, or nil, and the text after it.
local function split_label(text)
  for _, pattern in ipairs({ "^([%a.]+) +(.+)$", "^(§§) *(.+)$", "^(§) *(.+)$", "^(¶¶) *(.+)$", "^(¶) *(.+)$" }) do
    local label, rest = text:match(pattern)
    if label and LABELS[label:lower()] then return label, rest end
  end
  return nil, text
end

-- Whether a locator's text, after its label, starts with a range or a list of
-- numbers, as in "449-450", "1.1 and 4.1" or "1.1, 4.1".
local function is_plural(text)
  local number, mark, rest = text:match("^([^%s,;:]+)([,;:]?) *(.*)$")
  if is_range(number) then return true end
  local word, after = rest:match("^(%S+) *(.*)$")
  if word and JOINS[word] then
    word = after:match("^%S+")
  elseif mark ~= "," then
    return false
  end
  word = word and word:gsub("[,;:%)]+$", "")
  return word ~= nil and (is_number(word) or is_range(word))
end

-- The label that starts a locator, as written, and the form it should print.
-- citeproc's own choice is plural for any second word, as in
-- "Secs. 9.3, p. 449", so the filter chooses the form. A number with no label
-- is a page, as it is to citeproc, unless the author put braces around it.
-- Returns nil when there is nothing to change.
local function printed_label(locator, braced)
  local label, rest = split_label((locator:gsub(NBSP, " ")))
  local first = rest:match("^[^%s,;:]+") or ""
  local numeric = is_number(first) or is_range(first)
  if not label then
    if braced or not (numeric and (first:find("%d") or first == rest)) then return nil end
    return "", LABELS["page"][is_plural(rest) and 2 or 1]
  end
  -- "part of the proof" and "note that ..." are words, not a label.
  if not numeric and first:find("^%l") then return label, label end
  local forms = LABELS[label:lower()]
  if not numeric then return label, forms[3] end
  return label, forms[is_plural(rest) and 2 or 1]
end

-- Write "p.5" as "p. 5". A capital letter, as in "Section A.2", is not a label.
local function space_label(text)
  local label = text:match("^(%a[%a.]*%.)%d")
  if not label or label:find("^%u%.$") or not LABELS[label:lower()] then return text end
  return label .. NBSP .. text:sub(#label + 1)
end

-- Print a hyphenated word with its hyphen, and a range with a dash. citeproc
-- turns every hyphen of a locator into a dash unless one is escaped.
local function mark_hyphens(text)
  text = space_label(text)
  local parts = {}
  for word in (text:gsub(NBSP, "\0") .. "\0"):gmatch("([^\0]*)\0") do
    local before, core, after = word:match("^([%(\"'§¶]*)(.-)([%)%.,:;\"']*)$")
    core = core:gsub("[^,]+", function(piece)
      return (piece:gsub("%-", is_range(piece) and EN_DASH or "\\-"))
    end)
    table.insert(parts, before .. core .. after)
  end
  return table.concat(parts, NBSP)
end

-- The locator's text as plain words, or nil when it holds something that
-- citeproc prints as raw HTML in a locator, such as a link or emphasis. Quotes
-- are always double here, because citeproc turns the inner of two nested pairs single.
local function plain_words(inlines)
  local out = pandoc.Inlines({})
  for _, inline in ipairs(inlines) do
    if inline.t == "Str" then
      out:insert(pandoc.Str(mark_hyphens(inline.text)))
    elseif inline.t == "Space" or inline.t == "SoftBreak" then
      out:insert(pandoc.Space())
    elseif inline.t == "Quoted" then
      local inside = plain_words(inline.content)
      if not inside then return nil end
      out:insert(pandoc.Str("\u{201c}"))
      out:extend(inside)
      out:insert(pandoc.Str("\u{201d}"))
    else
      return nil
    end
  end
  return out
end

-- Split a citation's suffix into the text before its locator, the locator
-- without its braces, the text after it, and whether it had braces. Returns nil
-- when there is no locator.
local function split_suffix(suffix, in_text)
  local first = 1
  if suffix[1] and suffix[1].t == "Str" and suffix[1].text == "," then
    first = 2
    while suffix[first] and suffix[first].t == "Space" do first = first + 1 end
  elseif not in_text then
    return nil
  end
  if not suffix[first] then return nil end

  local before, locator, after = pandoc.Inlines({}), pandoc.Inlines({}), pandoc.Inlines({})
  for i = 1, first - 1 do before:insert(suffix[i]) end
  local braced = suffix[first].t == "Str" and suffix[first].text:sub(1, 1) == "{"
  local closed = false
  for i = first, #suffix do
    local inline = suffix[i]
    if closed then
      after:insert(inline)
    else
      locator:insert(inline:clone())
      closed = braced and inline.t == "Str" and inline.text:sub(-1) == "}"
    end
  end
  if braced then
    if not closed then return nil end
    locator[1].text = locator[1].text:sub(2)
    locator[#locator].text = locator[#locator].text:sub(1, -2)
  end
  if pandoc.utils.stringify(locator):find("[][{}]") then return nil end
  return before, locator, after, braced
end

local function brace_locator(suffix, in_text)
  local before, locator, after, braced = split_suffix(suffix, in_text)
  locator = before and plain_words(locator)
  if not locator then return suffix end
  local label, short = printed_label(pandoc.utils.stringify(locator), braced)
  if label then
    -- citeproc prints a "nocase" span as written, and reads no label in it.
    local text = locator[1].text:sub(#label + 1)
    if text ~= "" and text:sub(1, #NBSP) ~= NBSP then text = NBSP .. text end
    locator[1].text = short .. text
    locator = pandoc.Inlines({ pandoc.Span(locator, pandoc.Attr("", { "nocase" })) })
  end
  before:insert(pandoc.Str("{"))
  before:extend(locator)
  before:insert(pandoc.Str("}"))
  before:extend(after)
  return before
end

function Cite(c)
  local in_text = false
  for _, cit in ipairs(c.citations) do
    in_text = in_text or cit.mode == "AuthorInText"
  end
  for _, cit in ipairs(c.citations) do
    cit.suffix = brace_locator(cit.suffix, cit.mode == "AuthorInText")
    if not in_text then cit.mode = "SuppressAuthor" end
  end
  return c
end
