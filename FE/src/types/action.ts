export type ObjectCondition = {
    label: string
    count?: number
    min_instances?: number
    max_instances?: number
}

export type ActionQuery = {
    id: number
    description: string
    ocr: string
    speech: string
    objects: ObjectCondition[]
}