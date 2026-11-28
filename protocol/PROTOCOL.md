# Boomerang Australia UI protocol (v1)

This is the language-independent contract between a game server (C++, Rust or
Python) and any UI: terminal, graphical or web. The GUI client lives in
`code-gui`; the schema lives here so every codebase can implement it.

## Transport

TCP port **2048**. Frames are unchanged from the existing implementations:

```
<type><utf8-byte-length>\n<payload-bytes>
```

- `type` is one ASCII character.
- `length` is the number of **UTF-8 bytes** in the payload (not characters).
- Maximum payload: `65536` bytes.
- The byte order is plain bytes; there is no extra encoding layer.

## Capability handshake

Immediately after connecting, a client MAY send:

```
H{"v":1,"structured":true,"ui":"web"}
```

- `ui` is a free-form label (`terminal`, `desktop`, `web`, ...).
- The server reads the first frame from each connection with a short timeout
  (100 ms is enough). If it is a valid `H` frame with `v == 1` and
  `structured == true`, the connection uses **structured mode**.
- Otherwise the connection uses **legacy mode** (the original text protocol).
- Unknown hello versions fall back to legacy mode.

This keeps old clients working while new UIs get machine-readable prompts.

## Structured mode frames

All payloads are UTF-8 JSON objects.

### `M` — message / log line

```json
{"kind":"message","text":"Connected as Player 0.\n"}
```

### `P` — prompt requiring an answer

```json
{
  "kind": "prompt",
  "id": "p1",
  "title": "Choose a card to draft.",
  "mode": "cards",
  "choices": [
    {
      "id": "A",
      "label": "The Bungle Bungles",
      "attributes": {
        "Number": "1",
        "Region": "Western Australia",
        "Collection": "Leaves",
        "Animal": "-",
        "Activity": "Indigenous Culture"
      }
    }
  ],
  "allowText": true
}
```

`mode` is one of:

| Mode      | Meaning                                  | UI rendering                     |
|-----------|------------------------------------------|----------------------------------|
| `cards`   | Draft/Throw card choice                  | Responsive grid of clickable cards |
| `buttons` | Numbered activity choice                 | Flow of buttons                  |
| `text`    | Free-form answer                         | Text entry only                  |

- `id` is assigned by the server per connection (`p1`, `p2`, ...). The client
  echoes it in the answer so late answers can be matched.
- `choices` is empty for `text` prompts.
- `attributes` is an ordered string-to-string map of extra facts to display.
- `allowText` tells the UI whether typed answers are also accepted.

### `A` — answer from client

```json
{"id":"p1","value":"A"}
```

`value` is a choice `id` or a free-form string.

### `F` — finish

```json
{"kind":"finish","text":"Game finished."}
```

The game is over after this frame; the connection is then closed.

## Legacy mode (unchanged)

- `M` — plain text message
- `Q` — plain text question, old prompt format
- `A` — plain text answer
- `F` — empty payload

Servers render the same structured `Prompt` back into the old text format for
legacy clients. Clients that send `H` never see the old text prompts.

## Engine-facing abstraction (per language)

The game engine must not know about sockets or UI toolkits. It produces:

```
Prompt {
    title: string,
    mode: "cards" | "buttons" | "text",
    choices: [Choice { id, label, attributes }]
}
```

and receives back the chosen `id` (or free text). The transport layer:

1. assigns the prompt `id`,
2. serialises `Prompt` as a `P` frame in structured mode (or calls
   `render_prompt()` for legacy mode),
3. validates the returned answer against `choices`,
4. re-prompts with a structured `M` error when the answer is invalid.

`render_prompt()` must reproduce the existing text exactly, including the
lines `Type a card letter or symbol: ` and `Type a number: `.

## Files

- `schema.json` — JSON Schema for all structured payloads.
- `examples.json` — annotated example frame payloads.
