// Sorts and filters table.sortable. The first cell of a row is a picture, the second is the name.
// The filter also looks in data-search of the row.
const table = document.querySelector<HTMLTableElement>('table.sortable')!;
const body = table.tBodies[0]!;
const heads = [...table.querySelectorAll('th')];
const value = (row: HTMLTableRowElement, i: number) => row.cells[i + 1]!.dataset.value!;

heads.forEach((head, i) => {
	head.querySelector('button')!.addEventListener('click', () => {
		// Names start with A, numbers start with the highest.
		const first = i === 0 ? 'ascending' : 'descending';
		const second = i === 0 ? 'descending' : 'ascending';
		const order = head.getAttribute('aria-sort') === first ? second : first;
		heads.forEach((h) => h.setAttribute('aria-sort', h === head ? order : 'none'));
		const sign = order === 'ascending' ? 1 : -1;
		body.append(
			...[...body.rows].sort((a, b) => {
				const [x, y] = [value(a, i), value(b, i)];
				// Rows without a value are always last.
				if (!x || !y) return Number(!x) - Number(!y);
				const difference = Number(x) - Number(y);
				return sign * (Number.isNaN(difference) ? x.localeCompare(y) : difference);
			}),
		);
	});
});

document.querySelector<HTMLInputElement>('#filter')!.addEventListener('input', (event) => {
	const text = (event.target as HTMLInputElement).value.trim().toLowerCase();
	for (const row of body.rows) row.hidden = !`${value(row, 0)} ${row.dataset.search ?? ''}`.toLowerCase().includes(text);
});
