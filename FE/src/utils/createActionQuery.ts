import type { ActionQuery } from '../types/action'

let nextId = 1

export function createActionQuery(): ActionQuery {
    return { id: nextId++, description: '', ocr: '', speech: '', objects: [] }
}