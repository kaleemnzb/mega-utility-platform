/**
 * Cross-field checks that JSON Schema cannot express portably for question groups.
 * Run this after validating a lesson with lesson-content.schema.json.
 *
 * @param {object} lesson
 * @returns {string[]} Human-readable violations.
 */
export function validateQuestionGroupInvariants(lesson) {
  const failures = [];
  for (const [index, block] of (lesson.blocks ?? []).entries()) {
    if (block.type !== "questionGroup" || block.questionType !== "mcq") continue;

    const optionIds = (block.options ?? []).map((option) => option.id);
    if (new Set(optionIds).size !== optionIds.length) {
      failures.push(`blocks[${index}]: MCQ option IDs must be unique within the question`);
    }

    if (block.answer === undefined) continue;
    const answerIds = typeof block.answer === "string" ? [block.answer] : block.answer;
    if (!Array.isArray(answerIds) || answerIds.length < 1) {
      failures.push(`blocks[${index}]: an MCQ answer must identify one or more option IDs`);
      continue;
    }
    if (new Set(answerIds).size !== answerIds.length) {
      failures.push(`blocks[${index}]: an MCQ answer cannot repeat an option ID`);
    }
    for (const answerId of answerIds) {
      if (!optionIds.includes(answerId)) {
        failures.push(`blocks[${index}]: answer references nonexistent option ID "${answerId}"`);
      }
    }
  }
  return failures;
}
