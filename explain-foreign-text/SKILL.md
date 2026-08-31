---
name: explain-foreign-text
description: "Use only when explicitly requested to explain a foreign-language text. Clarify its meaning, wording, and relevant context."
metadata:
  version: "0.1.3"
  source: "Original"
---

## Analysis

1. Identify the source language and segment the text into words and grammatical units according to context.
2. Add contextual pronunciation annotations where needed:
   - Place each annotation next to the relevant source text. Explain special pronunciations in the word-by-word analysis.
   - If context does not resolve multiple possible annotations, give the main possibilities and explain the ambiguity instead of guessing.
3. Identify the structural roles that are actually present, such as topic, subject, predicate, object, modifier, particle, complement, or omitted element. Use the source language's terminology.
4. Explain the text's overall meaning in one clear, natural sentence.
5. Explain words in source order, treating fixed expressions and compounds as units.
   - Keep ordinary words brief.
   - For special words or pronunciations, explain what is special and why.
   - Use separate paragraphs for separate points.
   - Check a reliable dictionary or corpus for each explanation, and add the source link next to the relevant claim.
6. Include only grammar that affects understanding. When describing a pattern, label each part's role in source order.

## Output Format

Always use the following numbered sections in order, with individual items listed clearly:

1. **Original and Annotation**
   - Language: ...
   - Original: ...
   - Annotation: ... (when annotations can be placed next to the source text)
2. **Structure**
   1. ...
   2. ...
3. **Overall Meaning**
   - ...
4. **Word-by-Word Analysis**
   1. `source form (annotation)`

      ...

      ...
   2. ...
5. **Grammar Points**
   1. ...
   2. ...

## Accuracy

- Distinguish grammatical errors from valid but unnatural usage and from regional, historical, or register differences.
- Mark uncertainty around archaic language, dialect, slang, or low-confidence annotations. Check available dictionaries or corpora when verification could change the conclusion.

## Example

Input: `五月雨は緑色`

1. **Original and Annotation**
   - Language: Japanese
   - Original: 五月雨は緑色
   - Annotation: 五月雨（さみだれ）は緑色（みどりいろ）
2. **Structure**
   1. Topic: `五月雨は`
   2. Nominal predicate: `緑色（だ）`; the copula `だ` is omitted.
3. **Overall Meaning**
   - The early-summer rains are green.
4. **Word-by-Word Analysis**
   1. `五月雨（さみだれ）`

      `五月雨` is a common noun, not a proper noun. It means the prolonged rains around the fifth month of the traditional lunar calendar: the Japanese rainy season. [Nihon Kokugo Daijiten](https://kotobank.jp/word/%E4%BA%94%E6%9C%88%E9%9B%A8-510965)

      `さみだれ` is jukujikun: the pronunciation belongs to `五月雨` as a whole and cannot be produced by combining the ordinary pronunciations of `五`, `月`, and `雨`. [Agency for Cultural Affairs: Guide to the Jōyō Kanji Table](https://www.bunka.go.jp/kokugo_nihongo/sisaku/joho/joho/kakuki/14/tosin02/01.html), [On-Kun Index](https://www.bunka.go.jp/kokugo_nihongo/sisaku/joho/joho/kijun/naikaku/kanji/joyokanjisakuin/index.html)

      The element `さ` is considered cognate with the `さ` in `五月（さつき）`. Because `さつき` refers to the fifth month of the traditional lunar calendar, this element points to the season when the rain occurs. [Nihon Kokugo Daijiten](https://kotobank.jp/word/%E4%BA%94%E6%9C%88%E9%9B%A8-510965)

      `みだれ` is commonly explained as related to `水垂れ`, evoking dripping water or falling rain. This etymology is not certain, so it should be presented only as a common explanation. [Digital Daijisen](https://kotobank.jp/word/%E4%BA%94%E6%9C%88%E9%9B%A8-510965)

      In traditional haiku vocabulary, `五月雨` is also a summer kigo. [International Research Center for Japanese Studies: Kigo Search](https://lapis.nichibun.ac.jp/kigo/data/03/03111767.html)

      In the source text, it is the topic and means the prolonged rains of the rainy season.
   2. `は`

      A topic particle marking `五月雨` as what the text is about; here it is pronounced `わ`.
   3. `緑色（みどりいろ）`

      A noun meaning “green”; it functions as the predicate in the source text.
5. **Grammar Points**
   1. The basic pattern is `A [subject/topic] + は [topic particle] + B（だ） [predicate]`, meaning “A is B.”
   2. The sentence-final copula `だ` is omitted, making the expression more concise.
