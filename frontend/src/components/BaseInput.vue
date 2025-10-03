<template>
    <div class="form-row">
      <label v-if="label" class="label" :for="id">{{ label }}</label>
      <input
        :id="id" :type="type" class="input"
        :placeholder="placeholder"
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        :autocomplete="autocomplete"
        :maxlength="maxlength"
        :minlength="minlength"
        :disabled="disabled"
      />
      <div v-if="error" class="error">{{ error }}</div>
    </div>
  </template>
  
  <script setup>
  defineProps({
    modelValue: [String, Number],
    label: String,
    id: String,
    type: { type: String, default: 'text' },
    placeholder: String,
    autocomplete: String,
    maxlength: Number,
    minlength: Number,
    disabled: Boolean,
    error: String
  })
  defineEmits(['update:modelValue'])
  </script>
  