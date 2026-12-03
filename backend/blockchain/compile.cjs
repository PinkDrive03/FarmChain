const fs = require('node:fs');
const path = require('node:path');
const solc = require('solc');
const source = fs.readFileSync(path.join(__dirname, 'contracts/FarmChainEvidence.sol'), 'utf8');
const output = JSON.parse(solc.compile(JSON.stringify({language:'Solidity', sources:{'FarmChainEvidence.sol':{content:source}}, settings:{optimizer:{enabled:true,runs:200},evmVersion:'paris',outputSelection:{'*':{'*':['abi','evm.bytecode.object']}}}})));
for (const error of output.errors || []) { if (error.severity === 'error') throw new Error(error.formattedMessage); }
const compiled = output.contracts['FarmChainEvidence.sol'].FarmChainEvidence;
fs.writeFileSync(path.join(__dirname,'FarmChainEvidence.json'), JSON.stringify({compiler:solc.version(),abi:compiled.abi,bytecode:'0x'+compiled.evm.bytecode.object},null,2)+'\n');
console.log('Compiled FarmChainEvidence');
