-- Shared helper for the Lua filters in this directory (docx-vecf.lua and
-- expand-macros.lua). Not a filter itself: each filter loads it with
-- dofile(<its own directory> .. "brace-group.lua").

local M = {}

-- Index just past the brace group whose "{" is at `open`, or nil when the
-- group is not closed. A backslash escapes the next character.
function M.group_end(text, open)
  local depth = 0
  local i = open
  while i <= #text do
    local c = text:sub(i, i)
    if c == "\\" then
      i = i + 1
    elseif c == "{" then
      depth = depth + 1
    elseif c == "}" then
      depth = depth - 1
      if depth == 0 then
        return i + 1
      end
    end
    i = i + 1
  end
  return nil
end

return M
