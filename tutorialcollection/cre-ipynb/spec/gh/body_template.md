## {{ category }}

{{ description }}

{% if spec_ref %}
## References

{{ spec_ref }}
{% endif %}

## Location

`{{ location }}`

{% if depends_on %}
## Depends On

{% for dep in depends_on %}
- {{ dep }}
{% endfor %}
{% endif %}

{% if status.notes %}
## Notes

{% for note in status.notes %}
- {{ note }}
{% endfor %}
{% endif %}

---
🤖 Generated with [Claude Code](https://claude.com/claude-code)
